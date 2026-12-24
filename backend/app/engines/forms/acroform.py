"""Reading, filling and flattening PDF forms (AcroForm)."""

import contextlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pikepdf
from pikepdf import Array, Dictionary, Name, Page, Pdf, String

from app.engines.pdf.document import ToolError, document_bytes, open_document
from app.engines.pdf.find import decode
from app.engines.pdf.forms_draw import Appearances, Look
from app.engines.pdf.overlay import own_resources

READ_ONLY, REQUIRED = 1 << 0, 1 << 1
MULTILINE, PASSWORD, COMB = 1 << 12, 1 << 13, 1 << 24
RADIO, PUSHBUTTON, COMBO = 1 << 15, 1 << 16, 1 << 17
INHERITED = ("/FT", "/Ff", "/V", "/DV", "/DA", "/Q", "/Opt", "/MaxLen")
MAX_FIELDS = 20000


class PdfFormError(ToolError):
    """The form or the given values cannot be used."""

    default_code = "INVALID_PARAMETERS"


@dataclass
class PdfFormFieldInfo:
    name: str
    fieldType: str
    value: str | bool | None
    defaultValue: str | bool | None
    readOnly: bool
    required: bool
    multiline: bool
    options: list[str] = field(default_factory=list)
    page: int | None = None
    rect: list[float] | None = None
    objectId: int = 0
    maxLength: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "fieldType": self.fieldType,
            "value": self.value,
            "defaultValue": self.defaultValue,
            "readOnly": self.readOnly,
            "required": self.required,
            "multiline": self.multiline,
            "options": self.options,
            "page": self.page,
            "rect": self.rect,
            "objectId": self.objectId,
        }


@dataclass
class PdfFormInspectionResult:
    hasAcroForm: bool
    hasXfa: bool
    pageCount: int
    fieldCount: int
    fields: list[PdfFormFieldInfo]
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "hasAcroForm": self.hasAcroForm,
            "hasXfa": self.hasXfa,
            "pageCount": self.pageCount,
            "fieldCount": self.fieldCount,
            "fields": [f.to_dict() for f in self.fields],
            "warnings": self.warnings,
        }


@dataclass
class FormFillResult:
    outputBytes: bytes
    pageCount: int
    updatedFieldsCount: int
    flattened: bool
    fieldsRemaining: int
    warnings: list[str] = field(default_factory=list)


@dataclass
class _Field:
    """A field with everything it inherits, and the boxes that show it."""

    obj: Any
    name: str
    values: dict[str, Any]
    widgets: list[Any]

    @property
    def flags(self) -> int:
        return int(self.values.get("/Ff", 0))

    @property
    def kind(self) -> str:
        flags = self.flags
        match str(self.values.get("/FT")):
            case "/Tx":
                return "text"
            case "/Sig":
                return "signature"
            case "/Ch":
                return "dropdown" if flags & COMBO else "listbox"
            case "/Btn":
                if flags & PUSHBUTTON:
                    return "pushbutton"
                return "radio" if flags & RADIO else "checkbox"
        return "unknown"

    @property
    def choices(self) -> list[tuple[str, str]]:
        """Stored value and shown label of each option."""
        labels = self.values.get("/Opt")
        given = list(labels) if isinstance(labels, Array) else []
        if self.kind in ("dropdown", "listbox"):
            pairs = []
            for option in given:
                if isinstance(option, Array) and len(option) >= 2:
                    pairs.append((_text(option[0]), _text(option[1])))
                else:
                    pairs.append((_text(option), _text(option)))
            return pairs
        if self.kind in ("radio", "checkbox"):
            states: dict[str, str] = {}
            for number, widget in enumerate(self.widgets):
                state = _on_state(widget)
                if state:
                    label = _text(given[number]) if number < len(given) else state
                    states.setdefault(state, label)
            return list(states.items())
        return []

    def value(self, key: str = "/V") -> str | bool | None:
        raw = self.values.get(key)
        if self.kind == "checkbox":
            state = raw if raw is not None else self.obj.get("/AS")
            return state is not None and str(state) not in ("/Off", "")
        if self.kind == "radio":
            if raw is None or str(raw) in ("/Off", ""):
                return None
            state = str(raw).removeprefix("/")
            return dict(self.choices).get(state, state)
        if isinstance(raw, Array):
            raw = raw[0] if len(raw) else None
        if raw is None or isinstance(raw, Dictionary):
            return None
        text = _text(raw)
        return dict(self.choices).get(text, text)


class PdfFormEngine:
    @classmethod
    def inspect_forms(cls, content: bytes) -> PdfFormInspectionResult:
        with open_document(content) as pdf:
            form = _form(pdf)
            if form is None:
                return PdfFormInspectionResult(False, False, len(pdf.pages), 0, [], [])
            places = _places(pdf)
            fields = [_describe(f, places) for f in _fields(form)]
            warnings = []
            if "/XFA" in form:
                warnings.append(
                    "This form also has XFA data, which is not supported. Only the standard "
                    "form fields can be filled, and the XFA data is removed when you save."
                )
            if any(f.fieldType == "signature" for f in fields):
                warnings.append(
                    "The document has signature fields. Filling the form does not sign it, and "
                    "existing digital signatures become invalid."
                )
            return PdfFormInspectionResult(
                True, "/XFA" in form, len(pdf.pages), len(fields), fields, warnings
            )

    @classmethod
    def fill_forms(
        cls,
        content: bytes,
        field_values: dict[str, Any],
        *,
        flatten: bool = False,
        validate_required: bool = True,
    ) -> FormFillResult:
        """Set values, draw them, and optionally make them a fixed part of the page."""
        if not isinstance(field_values, dict):
            raise PdfFormError("'fieldValues' must be an object with field names and values.")
        warnings = cls.inspect_forms(content).warnings
        with open_document(content) as pdf:
            form = _form(pdf)
            fields = _fields(form) if form is not None else []
            if form is None or not fields:
                raise PdfFormError(
                    "No interactive AcroForm fields found in the document.", "NO_FORM_FIELDS"
                )
            if not field_values and not flatten:
                raise PdfFormError("Enter at least one value.")
            by_name = {f.name: f for f in fields}
            changes = [
                (_known(by_name, name), _checked(_known(by_name, name), value))
                for name, value in field_values.items()
            ]
            if validate_required:
                _check_required(fields, {f.name: value for f, value in changes})

            defaults = form.get("/DA")
            with Appearances(pdf) as looks:
                for item, value in changes:
                    _set_value(item, value)
                    _draw(looks, item, value, defaults)
                changed = {f.name for f, _ in changes}
                # Values that no program has drawn yet would be lost or stay invisible
                redraw = bool(form.get("/NeedAppearances", False))
                for item in fields:
                    if item.name in changed or item.kind in ("signature", "pushbutton", "unknown"):
                        continue
                    if any("/AP" not in w for w in item.widgets):
                        _draw(looks, item, _stored(item), defaults)
                    elif redraw:
                        with contextlib.suppress(ToolError):  # Keep the picture it has
                            _draw(looks, item, _stored(item), defaults)
                looks.apply()
                for key in ("/XFA", "/NeedAppearances"):
                    if key in form:
                        del form[key]
                if flatten:
                    _flatten(pdf)
                    del pdf.Root["/AcroForm"]
                pages = len(pdf.pages)
                output = document_bytes(pdf)
        return FormFillResult(
            outputBytes=output,
            pageCount=pages,
            updatedFieldsCount=len(changes),
            flattened=flatten,
            fieldsRemaining=0 if flatten else len(fields),
            warnings=warnings,
        )


def _text(value: Any) -> str:
    if isinstance(value, String):
        return decode(value)
    if isinstance(value, pikepdf.Stream):
        return decode(String(value.read_bytes()))
    return str(value).removeprefix("/")


def _form(pdf: Pdf) -> Any:
    form = pdf.Root.get("/AcroForm")
    return form if isinstance(form, Dictionary) else None


def _fields(form: Any) -> list[_Field]:
    found: list[_Field] = []
    seen: set[tuple[int, int]] = set()

    def visit(node: Any, prefix: str, above: dict[str, Any], depth: int) -> None:
        if not isinstance(node, Dictionary) or depth > 50 or len(found) >= MAX_FIELDS:
            return
        if node.is_indirect:
            if node.objgen in seen:
                return
            seen.add(node.objgen)
        part = _text(node["/T"]) if "/T" in node else ""
        name = ".".join(p for p in (prefix, part) if p)
        values = {**above, **{key: node[key] for key in INHERITED if key in node}}
        kids = [k for k in node.get("/Kids", []) if isinstance(k, Dictionary)]
        children = [k for k in kids if "/T" in k or "/Kids" in k]
        if children:
            for kid in children:
                visit(kid, name, values, depth + 1)
            return
        found.append(_Field(node, name or f"field_{len(found) + 1}", values, kids or [node]))

    for root in form.get("/Fields", []):
        visit(root, "", {}, 0)
    return found


def form_fields(pdf: Pdf) -> list[_Field]:
    form = _form(pdf)
    return _fields(form) if form is not None else []


def _places(pdf: Pdf) -> dict[tuple[int, int], int]:
    return {
        annotation.objgen: number
        for number, page in enumerate(pdf.pages, start=1)
        for annotation in page.obj.get("/Annots", [])
        if isinstance(annotation, Dictionary) and annotation.is_indirect
    }


def _describe(item: _Field, places: dict[tuple[int, int], int]) -> PdfFormFieldInfo:
    rect = next((w["/Rect"] for w in item.widgets if "/Rect" in w), None)
    limit = item.values.get("/MaxLen")
    choices = item.choices if item.kind != "checkbox" else []
    return PdfFormFieldInfo(
        name=item.name,
        fieldType=item.kind,
        value=item.value(),
        defaultValue=item.value("/DV") if "/DV" in item.values else None,
        readOnly=bool(item.flags & READ_ONLY),
        required=bool(item.flags & REQUIRED),
        multiline=item.kind == "text" and bool(item.flags & MULTILINE),
        options=list(dict.fromkeys(label for _, label in choices)),
        page=next((places[w.objgen] for w in item.widgets if w.objgen in places), None),
        rect=[float(v) for v in rect] if rect is not None else None,
        objectId=item.obj.objgen[0],
        maxLength=int(limit) if limit is not None else None,
    )


def _on_state(widget: Any) -> str | None:
    looks = widget.get("/AP", {})
    normal = looks.get("/N") if isinstance(looks, Dictionary) else None
    if isinstance(normal, Dictionary) and not isinstance(normal, pikepdf.Stream):
        state = next((k for k in normal.keys() if k != "/Off"), None)
        if state:
            return str(state).removeprefix("/")
    shown = str(widget.get("/AS", "/Off"))
    return shown.removeprefix("/") if shown != "/Off" else None


def _known(fields: dict[str, _Field], name: str) -> _Field:
    if name not in fields:
        raise PdfFormError(f"Unknown form field name: '{str(name)[:80]}'.")
    return fields[name]


def _checked(item: _Field, value: Any) -> str | bool:
    """Check a value and turn it into what the field stores."""
    kind = item.kind
    if kind in ("signature", "pushbutton", "unknown"):
        raise PdfFormError(f"Field '{item.name}' is a {kind} field and cannot be filled.")
    if value is not None and not isinstance(value, (str, bool, int, float)):
        raise PdfFormError(f"The value for '{item.name}' must be text or true/false.")
    if kind == "checkbox":
        states = [state for state, _ in item.choices]
        if isinstance(value, str) and value in states:
            result: str | bool = value
        else:
            text = str(value).strip().lower()
            if text not in ("true", "1", "yes", "on", "false", "0", "no", "off", "none", ""):
                raise PdfFormError(f"The value for '{item.name}' must be true or false.")
            result = text in ("true", "1", "yes", "on")
    elif kind == "text":
        result = "" if value is None else str(value)
        limit = item.values.get("/MaxLen")
        if limit is not None and len(result) > int(limit):
            raise PdfFormError(f"The value for '{item.name}' may have {int(limit)} characters.")
    else:
        text = "" if value is None or value is False else str(value)
        if text == "Off":
            text = ""
        result = next((key for key, label in item.choices if text in (key, label)), text)
        free = kind == "dropdown" and item.flags & (1 << 18)
        if text and result not in dict(item.choices) and not free:
            allowed = ", ".join(label for _, label in item.choices)
            raise PdfFormError(f"Invalid option for '{item.name}'. Allowed options: {allowed}.")
    if item.flags & READ_ONLY and not _same(item, result):
        raise PdfFormError(f"Form field '{item.name}' is read-only and cannot be changed.")
    return result


def _same(item: _Field, value: str | bool) -> bool:
    if item.kind == "checkbox":
        return bool(value) == item.value()
    return dict(item.choices).get(str(value), value) == (item.value() or "")


def _check_required(fields: list[_Field], new: dict[str, str | bool]) -> None:
    missing = [
        f.name for f in fields
        if f.flags & REQUIRED and not f.flags & READ_ONLY
        and f.kind not in ("pushbutton", "signature", "unknown")
        and _empty(new[f.name] if f.name in new else f.value())
    ]
    if missing:
        raise PdfFormError(f"Required form fields missing values: {', '.join(missing)}.")


def _empty(value: str | bool | None) -> bool:
    return value is None or value is False or (isinstance(value, str) and not value.strip())


def _stored(item: _Field) -> str | bool:
    raw = item.values.get("/V")
    if item.kind in ("checkbox", "radio"):
        state = str(raw if raw is not None else item.obj.get("/AS", "/Off")).removeprefix("/")
        return "" if state == "Off" else state
    if isinstance(raw, Array):
        raw = raw[0] if len(raw) else None
    return "" if raw is None else _text(raw)


def _set_value(item: _Field, value: str | bool) -> None:
    for node in _with_parents(item.obj):
        if node.objgen != item.obj.objgen and "/V" in node:
            del node["/V"]  # An old inherited value must not win over the new one
    if item.kind in ("checkbox", "radio"):
        item.obj.V = Name(f"/{_state(item, value)}")
        return
    for key in ("/RV", "/I"):  # Formatted text and selection index of the old value
        if key in item.obj:
            del item.obj[key]
    item.obj.V = String(str(value))


def _with_parents(node: Any) -> Iterator[Any]:
    for _ in range(50):
        yield node
        node = node.get("/Parent")
        if not isinstance(node, Dictionary):
            return


def _state(item: _Field, value: str | bool) -> str:
    if value is True:
        states = [state for state, _ in item.choices]
        return states[0] if states else "Yes"
    return str(value) if value else "Off"


def _draw(looks: Appearances, item: _Field, value: str | bool, defaults: Any) -> None:
    for widget in item.widgets:
        if "/Rect" not in widget:
            continue
        if item.kind in ("checkbox", "radio"):
            wanted = _state(item, value)
            own = _on_state(widget) or (wanted if wanted != "Off" else "Yes")
            normal = widget.get("/AP", {}).get("/N")
            complete = isinstance(normal, Dictionary) and not isinstance(
                normal, pikepdf.Stream
            ) and f"/{own}" in normal
            if not complete:
                looks.button(widget, own, round_shape=item.kind == "radio")
            widget.AS = Name(f"/{own}" if own == wanted else "/Off")
            continue
        text = dict(item.choices).get(str(value), str(value))
        limit = item.values.get("/MaxLen")
        flags = item.flags
        looks.text(widget, text, Look(
            style=_text(item.values.get("/DA", defaults) or ""),
            align=int(widget.get("/Q", item.values.get("/Q", 0))),
            multiline=item.kind == "text" and bool(flags & MULTILINE),
            hidden=item.kind == "text" and bool(flags & PASSWORD),
            cells=int(limit) if limit and item.kind == "text" and flags & COMB else 0,
            options=[label for _, label in item.choices] if item.kind == "listbox" else [],
        ))


def _flatten(pdf: Pdf) -> None:
    """Paint every field into its page and remove the interactive parts."""
    for page in pdf.pages:
        annotations = page.obj.get("/Annots")
        if not isinstance(annotations, Array):
            continue
        kept = Array()
        for annotation in annotations:
            if not isinstance(annotation, Dictionary) or annotation.get("/Subtype") != "/Widget":
                kept.append(annotation)
            else:
                _paint(page, annotation)
        if len(kept):
            page.obj.Annots = kept
        else:
            del page.obj["/Annots"]


def _paint(page: Page, widget: Any) -> None:
    helper = pikepdf.Annotation(widget)
    if "/AS" in widget:
        form = helper.get_appearance_stream(Name.N, widget.AS)
    else:
        form = helper.get_appearance_stream(Name.N)
    if not isinstance(form, pikepdf.Stream):
        return
    own_resources(page)
    name = page.add_resource(form, Name.XObject, prefix="SPdf")
    content = helper.get_page_content_for_appearance(name, page.rotation)
    page.contents_add(b"q\n", prepend=True)
    page.contents_add(b"\nQ\n" + content)
