"""ISO 32000-1 AcroForm Inspection, Validation, Filling & Flattening Engine.

Supports:
- Detecting interactive AcroForm fields (text, checkbox, radio, dropdown, listbox, signature)
- Extracting hierarchical field names, values, defaults, flags (readOnly, required), options,
  page number, and bounding rects
- Validating required fields, read-only rules, option choices, and signature limitations
- Populating fields cleanly and synthesizing normal appearance streams (/AP /N)
- Explicitly flattening forms into static page content streams while preserving appearance
- Honest detection and warning for unsupported proprietary dynamic XFA forms
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.engines.conversion.pdf_extractor import escape_pdf_literal
from app.engines.intelligence.inspector import PdfDocumentInspectionService
from app.engines.intelligence.validator import PdfValidationService
from app.engines.pdf_utils import (
    PdfStructureError,
    decode_pdf_hex_string,
    decode_pdf_literal,
    encode_pdf_string,
    extract_balanced_array,
    extract_inline_dict,
    extract_int,
    extract_name,
    extract_objects,
    extract_pdf_string,
    extract_rect,
    extract_ref,
    extract_refs_array,
    find_catalog_id,
    parse_trailer_refs,
    remove_dict_entry,
    resolve_page_ids,
    serialize_pdf,
    set_dict_entry,
    validate_pdf_header,
)


class PdfFormError(ValueError):
    """Raised when AcroForm inspection, validation, or filling fails."""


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
    widgetIds: list[int] = field(default_factory=list)
    onState: str = "Yes"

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


class PdfFormEngine:
    """Permissive ISO 32000-1 AcroForm inspection, filling, and flattening engine."""

    # ISO 32000-1 Table 220 & 226 Field Flags (/Ff)
    FLAG_READONLY = 1 << 0
    FLAG_REQUIRED = 1 << 1
    FLAG_MULTILINE = 1 << 12
    FLAG_RADIO = 1 << 15
    FLAG_PUSHBUTTON = 1 << 16
    FLAG_COMBO = 1 << 17

    @classmethod
    def inspect_forms(cls, content: bytes) -> PdfFormInspectionResult:
        """Inspect AcroForm structure, fields, options, and XFA status cleanly."""
        validate_pdf_header(content)
        insp = PdfDocumentInspectionService.inspect(content)
        if insp.isEncrypted:
            raise PdfFormError(
                "Document is encrypted. Please unlock the PDF before inspecting forms."
            )

        objects = extract_objects(content)
        catalog_id = find_catalog_id(objects, content)
        catalog_body = objects[catalog_id][1]
        pages_root_id = extract_ref(catalog_body, "Pages")
        if pages_root_id is None:
            raise PdfStructureError("Document Catalog missing /Pages root.")
        page_ids = resolve_page_ids(objects, pages_root_id)

        warnings: list[str] = []
        acroform_body = cls._resolve_acroform_body(catalog_body, objects)
        if acroform_body is None:
            return PdfFormInspectionResult(
                hasAcroForm=False,
                hasXfa=False,
                pageCount=len(page_ids),
                fieldCount=0,
                fields=[],
                warnings=[],
            )

        has_xfa = b"/XFA" in acroform_body
        if has_xfa:
            warnings.append(
                "Dynamic XFA payload detected. Proprietary Adobe XML Forms (XFA) are unsupported; "
                "only static AcroForm fields can be filled."
            )

        # Map each Widget annotation obj_id -> (page_number, rect)
        widget_page_map: dict[int, tuple[int, list[float] | None]] = {}
        for p_idx, pid in enumerate(page_ids):
            _, pbody = objects[pid]
            for aid in extract_refs_array(pbody, "Annots"):
                if aid in objects and extract_name(objects[aid][1], "Subtype") == "Widget":
                    widget_page_map[aid] = (p_idx + 1, extract_rect(objects[aid][1], "Rect"))

        root_field_refs = extract_refs_array(acroform_body, "Fields")
        collected: list[PdfFormFieldInfo] = []

        for fid in root_field_refs:
            cls._collect_field_recursive(
                obj_id=fid,
                objects=objects,
                widget_page_map=widget_page_map,
                collected=collected,
                parent_name="",
                inherited={},
                visited=set(),
            )

        if any(f.fieldType == "signature" for f in collected):
            warnings.append(
                "Document contains digital signature widgets (/Sig). Form processing cannot apply "
                "cryptographic signatures."
            )

        return PdfFormInspectionResult(
            hasAcroForm=True,
            hasXfa=has_xfa,
            pageCount=len(page_ids),
            fieldCount=len(collected),
            fields=collected,
            warnings=warnings,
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
        """Validate, populate, optionally flatten AcroForm fields, and verify output."""
        insp_res = cls.inspect_forms(content)
        if not insp_res.hasAcroForm or not insp_res.fields:
            raise PdfFormError("No interactive AcroForm fields found in document.")

        warnings = list(insp_res.warnings)
        fields_by_name = {f.name: f for f in insp_res.fields}

        # Validate submitted updates without logging or echoing field values
        for fname, raw_val in field_values.items():
            finfo = fields_by_name.get(fname)
            if finfo is None:
                raise PdfFormError(f"Unknown form field name: '{fname}'.")
            if finfo.readOnly and raw_val != finfo.value:
                raise PdfFormError(
                    f"Form field '{fname}' is read-only and cannot be modified."
                )
            if finfo.fieldType == "signature":
                raise PdfFormError(
                    f"Field '{fname}' is a signature field; cryptographic signing is unsupported "
                    "by form filling."
                )
            if finfo.fieldType == "pushbutton":
                raise PdfFormError(f"Field '{fname}' is a pushbutton and holds no fillable value.")
            if (
                finfo.fieldType in ("dropdown", "listbox", "radio")
                and finfo.options
                and raw_val is not None
                and str(raw_val) != ""
                and str(raw_val) != "Off"
            ):
                if str(raw_val) not in finfo.options:
                    raise PdfFormError(
                        f"Invalid option selected for '{fname}'. Allowed options: {finfo.options}."
                    )

        # Compute effective final values for required-field check
        effective_values: dict[str, Any] = {}
        for f in insp_res.fields:
            effective_values[f.name] = (
                field_values[f.name] if f.name in field_values else f.value
            )

        if validate_required:
            missing_req: list[str] = []
            for f in insp_res.fields:
                if f.required and not f.readOnly and f.fieldType not in ("pushbutton", "signature"):
                    ev = effective_values.get(f.name)
                    if f.fieldType == "checkbox":
                        if not cls._is_truthy_checkbox(ev, f.onState):
                            missing_req.append(f.name)
                    elif ev is None or str(ev).strip() == "" or str(ev) == "Off":
                        missing_req.append(f.name)
            if missing_req:
                raise PdfFormError(
                    f"Required form fields missing values: {', '.join(missing_req)}."
                )

        objects = extract_objects(content)
        catalog_id = find_catalog_id(objects, content)
        trailer_refs = parse_trailer_refs(content)
        info_id = trailer_refs["info"]
        pages_root_id = extract_ref(objects[catalog_id][1], "Pages")
        assert pages_root_id is not None
        page_ids = resolve_page_ids(objects, pages_root_id)

        max_id = max(objects.keys()) if objects else catalog_id

        def alloc_id() -> int:
            nonlocal max_id
            max_id += 1
            return max_id

        # Allocate standard Helvetica resource for appearance streams & flattening
        helv_id = alloc_id()
        objects[helv_id] = (
            0,
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        )

        updated_count = 0
        # Apply updates to target fields & widgets
        for f in insp_res.fields:
            if f.name not in field_values:
                continue
            new_val = field_values[f.name]
            f_gen, f_body = objects[f.objectId]

            if f.fieldType == "checkbox":
                checked = cls._is_truthy_checkbox(new_val, f.onState)
                state_name = f.onState if checked else "Off"
                val_bytes = f"/{state_name}".encode("ascii")
                f_body = set_dict_entry(f_body, "V", val_bytes)
                f_body = set_dict_entry(f_body, "AS", val_bytes)
                objects[f.objectId] = (f_gen, f_body)

                for wid in f.widgetIds:
                    if wid not in objects:
                        continue
                    w_gen, w_body = objects[wid]
                    rect = extract_rect(w_body, "Rect") or [0.0, 0.0, 14.0, 14.0]
                    w_box = abs(rect[2] - rect[0])
                    h_box = abs(rect[3] - rect[1])
                    on_id = cls._create_checkbox_ap(alloc_id, objects, w_box, h_box, True)
                    off_id = cls._create_checkbox_ap(alloc_id, objects, w_box, h_box, False)
                    w_body = set_dict_entry(w_body, "AS", val_bytes)
                    if wid == f.objectId:
                        w_body = set_dict_entry(w_body, "V", val_bytes)
                    ap_dict = (
                        f"<< /N << /{f.onState} {on_id} 0 R /Off {off_id} 0 R >> >>"
                    ).encode("ascii")
                    w_body = set_dict_entry(w_body, "AP", ap_dict)
                    objects[wid] = (w_gen, w_body)
                updated_count += 1

            elif f.fieldType == "radio":
                selected = str(new_val) if new_val else "Off"
                val_bytes = f"/{selected}".encode("ascii")
                f_body = set_dict_entry(f_body, "V", val_bytes)
                objects[f.objectId] = (f_gen, f_body)

                for wid in f.widgetIds:
                    if wid not in objects:
                        continue
                    w_gen, w_body = objects[wid]
                    kid_on = cls._extract_widget_on_state(w_body) or selected
                    is_selected = selected == kid_on and selected != "Off"
                    kid_state = f"/{kid_on}" if is_selected else "/Off"
                    w_body = set_dict_entry(w_body, "AS", kid_state.encode("ascii"))
                    rect = extract_rect(w_body, "Rect") or [0.0, 0.0, 14.0, 14.0]
                    w_box = abs(rect[2] - rect[0])
                    h_box = abs(rect[3] - rect[1])
                    on_id = cls._create_radio_ap(alloc_id, objects, w_box, h_box, True)
                    off_id = cls._create_radio_ap(alloc_id, objects, w_box, h_box, False)
                    ap_dict = (
                        f"<< /N << /{kid_on} {on_id} 0 R /Off {off_id} 0 R >> >>"
                    ).encode("ascii")
                    w_body = set_dict_entry(w_body, "AP", ap_dict)
                    objects[wid] = (w_gen, w_body)
                updated_count += 1

            elif f.fieldType in ("text", "dropdown", "listbox"):
                str_val = "" if new_val is None else str(new_val)
                f_body = set_dict_entry(f_body, "V", encode_pdf_string(str_val))
                objects[f.objectId] = (f_gen, f_body)

                for wid in f.widgetIds:
                    if wid not in objects:
                        continue
                    w_gen, w_body = objects[wid]
                    rect = extract_rect(w_body, "Rect") or [0.0, 0.0, 150.0, 22.0]
                    w_box = max(10.0, abs(rect[2] - rect[0]))
                    h_box = max(10.0, abs(rect[3] - rect[1]))
                    ap_id = cls._create_text_ap(
                        alloc_id, objects, helv_id, w_box, h_box, str_val, f.multiline
                    )
                    if wid == f.objectId:
                        w_body = set_dict_entry(w_body, "V", encode_pdf_string(str_val))
                    w_body = set_dict_entry(
                        w_body, "AP", f"<< /N {ap_id} 0 R >>".encode("ascii")
                    )
                    objects[wid] = (w_gen, w_body)
                updated_count += 1

        # Explicitly set /NeedAppearances false on AcroForm if not flattening
        if not flatten:
            acro_ref = extract_ref(objects[catalog_id][1], "AcroForm")
            if acro_ref and acro_ref in objects:
                ag, ab = objects[acro_ref]
                objects[acro_ref] = (ag, set_dict_entry(ab, "NeedAppearances", b"false"))
            output_bytes = serialize_pdf(objects, catalog_id=catalog_id, info_id=info_id)
            val = PdfValidationService.validate(
                output_bytes,
                expected_min_pages=insp_res.pageCount,
                expected_min_form_fields=insp_res.fieldCount,
            )
            if not val.isValid:
                raise PdfStructureError(
                    f"Form fill output failed structural validation: {'; '.join(val.errors)}"
                )
            return FormFillResult(
                outputBytes=output_bytes,
                pageCount=insp_res.pageCount,
                updatedFieldsCount=updated_count,
                flattened=False,
                fieldsRemaining=insp_res.fieldCount,
                warnings=warnings,
            )

        # Explicit flattening: render widget values statically onto pages & remove /AcroForm
        page_flat_cmds: dict[int, list[str]] = {i: [] for i in range(len(page_ids))}
        widget_ids_all: set[int] = set()

        for f in insp_res.fields:
            eff_val = effective_values.get(f.name)
            for wid in f.widgetIds:
                widget_ids_all.add(wid)
                if wid not in objects:
                    continue
                _, w_body = objects[wid]
                p_ref = extract_ref(w_body, "P")
                target_p_idx: int | None = None
                if p_ref and p_ref in page_ids:
                    target_p_idx = page_ids.index(p_ref)
                elif f.page is not None:
                    target_p_idx = f.page - 1
                else:
                    # Locate via page /Annots scan
                    for pi, pid in enumerate(page_ids):
                        if wid in extract_refs_array(objects[pid][1], "Annots"):
                            target_p_idx = pi
                            break
                if target_p_idx is None:
                    continue

                w_rect = extract_rect(w_body, "Rect") or f.rect
                if not w_rect:
                    continue
                llx, lly = min(w_rect[0], w_rect[2]), min(w_rect[1], w_rect[3])
                w_box = max(4.0, abs(w_rect[2] - w_rect[0]))
                h_box = max(4.0, abs(w_rect[3] - w_rect[1]))

                if f.fieldType == "checkbox":
                    checked = cls._is_truthy_checkbox(eff_val, f.onState)
                    box_cmd = (
                        f"q 0.98 0.98 0.98 rg 0.3 0.3 0.3 RG 1 w "
                        f"{llx:.2f} {lly:.2f} {w_box:.2f} {h_box:.2f} re B"
                    )
                    cmds = [box_cmd]
                    if checked:
                        cmds.append(
                            f"0.1 0.1 0.1 RG 1.8 w "
                            f"{llx + w_box * 0.2:.2f} {lly + h_box * 0.48:.2f} m "
                            f"{llx + w_box * 0.42:.2f} {lly + h_box * 0.22:.2f} l "
                            f"{llx + w_box * 0.82:.2f} {lly + h_box * 0.78:.2f} l S"
                        )
                    cmds.append("Q")
                    page_flat_cmds[target_p_idx].append("\n".join(cmds))

                elif f.fieldType == "radio":
                    as_state = extract_name(w_body, "AS")
                    w_kid_on = cls._extract_widget_on_state(w_body)
                    is_on = (as_state and as_state != "Off") or (
                        eff_val is not None and w_kid_on is not None and str(eff_val) == w_kid_on
                    )
                    cx, cy = llx + w_box / 2.0, lly + h_box / 2.0
                    rad = min(w_box, h_box) * 0.42
                    circle_path = cls._circle_bezier(cx, cy, rad)
                    cmds = [f"q 1 w 0.3 0.3 0.3 RG {circle_path} S"]
                    if is_on:
                        inner = cls._circle_bezier(cx, cy, rad * 0.55)
                        cmds.append(f"0.1 0.1 0.1 rg {inner} f")
                    cmds.append("Q")
                    page_flat_cmds[target_p_idx].append("\n".join(cmds))

                else:
                    txt = "" if eff_val is None else str(eff_val)
                    escaped = escape_pdf_literal(txt)
                    fs = max(8.0, min(14.0, h_box * 0.6))
                    ty = lly + max(2.0, (h_box - fs) / 2.0 + 1.5)
                    box_cmd = (
                        f"q 0.98 0.99 1 rg 0.5 0.5 0.5 RG 0.8 w "
                        f"{llx:.2f} {lly:.2f} {w_box:.2f} {h_box:.2f} re B"
                    )
                    text_cmd = (
                        f"BT /F_FL_H {fs:.1f} Tf 0.05 0.05 0.05 rg "
                        f"{llx + 4:.2f} {ty:.2f} Td ({escaped}) Tj ET Q"
                    )
                    cmds = [box_cmd, text_cmd]
                    page_flat_cmds[target_p_idx].append("\n".join(cmds))

        # Write flattened streams & strip widget annotations from every page
        for p_idx, pid in enumerate(page_ids):
            p_gen, pbody = objects[pid]
            if page_flat_cmds[p_idx]:
                stream_bytes = ("\n".join(page_flat_cmds[p_idx]) + "\n").encode(
                    "latin-1", errors="replace"
                )
                flat_sid = alloc_id()
                objects[flat_sid] = (
                    0,
                    f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
                    + stream_bytes
                    + b"endstream",
                )
                single_c = extract_ref(pbody, "Contents")
                array_c = extract_refs_array(pbody, "Contents")
                if single_c is not None:
                    pbody = set_dict_entry(
                        pbody, "Contents", f"[ {single_c} 0 R {flat_sid} 0 R ]".encode("ascii")
                    )
                elif array_c:
                    refs_s = " ".join(f"{cid} 0 R" for cid in [*array_c, flat_sid])
                    pbody = set_dict_entry(pbody, "Contents", f"[ {refs_s} ]".encode("ascii"))
                else:
                    pbody = set_dict_entry(pbody, "Contents", f"{flat_sid} 0 R".encode("ascii"))

                pbody = cls._ensure_page_font(pbody, objects, "F_FL_H", helv_id)

            # Filter out Widget annotations while preserving markup annotations
            existing_annots = extract_refs_array(pbody, "Annots")
            kept_annots = [
                aid
                for aid in existing_annots
                if aid not in widget_ids_all
                and (aid in objects and extract_name(objects[aid][1], "Subtype") != "Widget")
            ]
            if kept_annots:
                pbody = set_dict_entry(
                    pbody,
                    "Annots",
                    ("[ " + " ".join(f"{aid} 0 R" for aid in kept_annots) + " ]").encode("ascii"),
                )
            else:
                pbody = remove_dict_entry(pbody, "Annots")

            objects[pid] = (p_gen, pbody)

        # Remove /AcroForm from Catalog
        c_gen, c_body = objects[catalog_id]
        objects[catalog_id] = (c_gen, remove_dict_entry(c_body, "AcroForm"))

        output_bytes = serialize_pdf(objects, catalog_id=catalog_id, info_id=info_id)
        val = PdfValidationService.validate(
            output_bytes, expected_min_pages=insp_res.pageCount
        )
        if not val.isValid:
            raise PdfStructureError(
                f"Flattened PDF failed validation: {'; '.join(val.errors)}"
            )

        return FormFillResult(
            outputBytes=output_bytes,
            pageCount=insp_res.pageCount,
            updatedFieldsCount=updated_count,
            flattened=True,
            fieldsRemaining=0,
            warnings=warnings,
        )

    @staticmethod
    def _resolve_acroform_body(
        catalog_body: bytes, objects: dict[int, tuple[int, bytes]]
    ) -> bytes | None:
        af_ref = extract_ref(catalog_body, "AcroForm")
        if af_ref and af_ref in objects:
            return objects[af_ref][1]
        return extract_inline_dict(catalog_body, "AcroForm")

    @classmethod
    def _collect_field_recursive(
        cls,
        obj_id: int,
        objects: dict[int, tuple[int, bytes]],
        widget_page_map: dict[int, tuple[int, list[float] | None]],
        collected: list[PdfFormFieldInfo],
        parent_name: str,
        inherited: dict[str, Any],
        visited: set[int],
    ) -> None:
        if obj_id in visited or obj_id not in objects:
            return
        visited.add(obj_id)

        body = objects[obj_id][1]
        partial_name = extract_pdf_string(body, "T")
        full_name = (
            f"{parent_name}.{partial_name}"
            if parent_name and partial_name
            else (partial_name or parent_name or f"field_{obj_id}")
        )

        ft = extract_name(body, "FT") or inherited.get("FT")
        ff = extract_int(body, "Ff")
        if ff is None:
            ff = int(inherited.get("Ff", 0))

        kids = extract_refs_array(body, "Kids")
        # Distinguish Field parent having child Fields vs Field having child Widget annotations
        kid_fields = [
            k
            for k in kids
            if k in objects and extract_pdf_string(objects[k][1], "T") is not None
        ]
        if kid_fields:
            next_inh = {"FT": ft, "Ff": ff}
            for k in kid_fields:
                cls._collect_field_recursive(
                    obj_id=k,
                    objects=objects,
                    widget_page_map=widget_page_map,
                    collected=collected,
                    parent_name=full_name,
                    inherited=next_inh,
                    visited=visited,
                )
            return

        # Terminal field node (merged widget OR parent field with kid Widgets)
        widget_ids = kids if kids else [obj_id]
        read_only = bool(ff & cls.FLAG_READONLY)
        required = bool(ff & cls.FLAG_REQUIRED)
        multiline = bool(ff & cls.FLAG_MULTILINE)

        options = cls._parse_options(body)
        on_state = cls._extract_widget_on_state(body) or "Yes"

        field_type = "unknown"
        if ft == "Tx":
            field_type = "text"
        elif ft == "Sig":
            field_type = "signature"
        elif ft == "Ch":
            field_type = "dropdown" if (ff & cls.FLAG_COMBO) else "listbox"
        elif ft == "Btn":
            if ff & cls.FLAG_PUSHBUTTON:
                field_type = "pushbutton"
            elif ff & cls.FLAG_RADIO:
                field_type = "radio"
                if not options:
                    radio_opts: list[str] = []
                    for wid in widget_ids:
                        if wid in objects:
                            ko = cls._extract_widget_on_state(objects[wid][1])
                            if ko and ko not in radio_opts:
                                radio_opts.append(ko)
                    options = radio_opts
            else:
                field_type = "checkbox"

        # Determine page association & bounding rect
        page_num: int | None = None
        rect: list[float] | None = extract_rect(body, "Rect")
        for wid in widget_ids:
            if wid in widget_page_map:
                page_num, w_rect = widget_page_map[wid]
                if rect is None:
                    rect = w_rect
                break

        raw_val = cls._extract_field_value(body, field_type, on_state)
        raw_def = cls._extract_field_value(body, field_type, on_state, key="DV")

        collected.append(
            PdfFormFieldInfo(
                name=full_name,
                fieldType=field_type,
                value=raw_val,
                defaultValue=raw_def,
                readOnly=read_only,
                required=required,
                multiline=multiline,
                options=options,
                page=page_num,
                rect=rect,
                objectId=obj_id,
                widgetIds=widget_ids,
                onState=on_state,
            )
        )

    @classmethod
    def _extract_field_value(
        cls, body: bytes, field_type: str, on_state: str, key: str = "V"
    ) -> str | bool | None:
        if field_type == "checkbox":
            nm = extract_name(body, key) or extract_name(body, "AS")
            if nm is None:
                return False
            return nm != "Off"
        if field_type == "radio":
            nm = extract_name(body, key)
            return None if (nm is None or nm == "Off") else nm
        s_val = extract_pdf_string(body, key)
        if s_val is not None:
            return s_val
        return extract_name(body, key)

    @staticmethod
    def _extract_widget_on_state(body: bytes) -> str | None:
        ap_dict = extract_inline_dict(body, "AP")
        search_area = ap_dict or body
        n_dict = extract_inline_dict(search_area, "N")
        if n_dict:
            for nm in re.finditer(rb"/([A-Za-z0-9_.+-]+)\s+\d+\s+\d+\s+R", n_dict):
                candidate = nm.group(1).decode("ascii", errors="ignore")
                if candidate != "Off":
                    return candidate
        as_name = extract_name(body, "AS")
        if as_name and as_name != "Off":
            return as_name
        return None

    @staticmethod
    def _parse_options(body: bytes) -> list[str]:
        arr = extract_balanced_array(body, "Opt")
        if not arr:
            return []
        inner = arr[1:-1]
        opts: list[str] = []
        # Detect pair elements [(export) (display)] or flat strings (item)
        pair_pat = re.compile(
            rb"\[\s*(\((?:\\.|[^\\)])*\)|<[^>]+>)\s+(\((?:\\.|[^\\)])*\)|<[^>]+>)\s*\]"
        )
        cleaned_inner = inner
        for pm in pair_pat.finditer(inner):
            tok = pm.group(1)
            val = (
                decode_pdf_literal(tok[1:-1])
                if tok.startswith(b"(")
                else decode_pdf_hex_string(tok[1:-1])
            )
            if val not in opts:
                opts.append(val)
        cleaned_inner = pair_pat.sub(b"", inner)
        for lm in re.finditer(rb"\((?:\\.|[^\\)])*\)", cleaned_inner):
            val = decode_pdf_literal(lm.group(0)[1:-1])
            if val not in opts:
                opts.append(val)
        for hm in re.finditer(rb"<([0-9a-fA-F\s]+)>", cleaned_inner):
            val = decode_pdf_hex_string(hm.group(1))
            if val not in opts:
                opts.append(val)
        return opts

    @staticmethod
    def _is_truthy_checkbox(val: Any, on_state: str) -> bool:
        if isinstance(val, bool):
            return val
        if val is None:
            return False
        s = str(val).strip().lower()
        return s in ("true", "1", "yes", "on", on_state.lower())

    @staticmethod
    def _circle_bezier(cx: float, cy: float, r: float) -> str:
        k = 0.55228475 * r
        return (
            f"{cx + r:.2f} {cy:.2f} m "
            f"{cx + r:.2f} {cy + k:.2f} {cx + k:.2f} {cy + r:.2f} {cx:.2f} {cy + r:.2f} c "
            f"{cx - k:.2f} {cy + r:.2f} {cx - r:.2f} {cy + k:.2f} {cx - r:.2f} {cy:.2f} c "
            f"{cx - r:.2f} {cy - k:.2f} {cx - k:.2f} {cy - r:.2f} {cx:.2f} {cy - r:.2f} c "
            f"{cx + k:.2f} {cy - r:.2f} {cx + r:.2f} {cy - k:.2f} {cx + r:.2f} {cy:.2f} c"
        )

    @staticmethod
    def _create_text_ap(
        alloc_id: Any,
        objects: dict[int, tuple[int, bytes]],
        helv_id: int,
        w: float,
        h: float,
        text: str,
        multiline: bool,
    ) -> int:
        ap_id = alloc_id()
        fs = max(8.0, min(14.0, h * 0.6))
        escaped = escape_pdf_literal(text)
        ty = h - fs - 4.0 if multiline else max(2.0, (h - fs) / 2.0 + 1.5)
        stream_str = (
            f"/Tx BMC\n"
            f"q 0.96 0.98 1 rg 0.4 0.5 0.65 RG 0.8 w 0.4 0.4 {w - 0.8:.2f} {h - 0.8:.2f} re B "
            f"BT /Helv {fs:.1f} Tf 0.05 0.05 0.05 rg 4 {ty:.2f} Td ({escaped}) Tj ET Q\n"
            f"EMC\n"
        ).encode("latin-1", errors="replace")
        stream_bytes = stream_str
        stream_len = len(stream_bytes)
        res_header = (
            f"<< /Type /XObject /Subtype /Form /BBox [ 0 0 {w:.2f} {h:.2f} ] "
            f"/Resources << /Font << /Helv {helv_id} 0 R >> >> /Length {stream_len} >>\n"
        )
        objects[ap_id] = (
            0,
            res_header.encode("ascii")
            + b"stream\n"
            + stream_bytes
            + b"\nendstream",
        )
        return int(ap_id)

    @staticmethod
    def _create_checkbox_ap(
        alloc_id: Callable[[], int],
        objects: dict[int, tuple[int, bytes]],
        w: float,
        h: float,
        checked: bool,
    ) -> int:
        ap_id = int(alloc_id())
        mark = (
            f" 0.1 0.1 0.1 RG 1.8 w "
            f"{w * 0.2:.2f} {h * 0.48:.2f} m "
            f"{w * 0.42:.2f} {h * 0.22:.2f} l "
            f"{w * 0.82:.2f} {h * 0.78:.2f} l S"
            if checked
            else ""
        )
        stream_str = (
            f"q 0.98 0.98 0.98 rg 0.3 0.3 0.3 RG 1 w 0.5 0.5 {w - 1:.2f} {h - 1:.2f} re B"
            f"{mark} Q\n"
        ).encode("ascii")
        objects[ap_id] = (
            0,
            f"<< /Type /XObject /Subtype /Form /BBox [ 0 0 {w:.2f} {h:.2f} ] "
            f"/Length {len(stream_str)} >>\nstream\n".encode("ascii")
            + stream_str
            + b"\nendstream",
        )
        return ap_id

    @classmethod
    def _create_radio_ap(
        cls,
        alloc_id: Callable[[], int],
        objects: dict[int, tuple[int, bytes]],
        w: float,
        h: float,
        selected: bool,
    ) -> int:
        ap_id = int(alloc_id())
        cx, cy = w / 2.0, h / 2.0
        r = min(w, h) * 0.42
        outer = cls._circle_bezier(cx, cy, r)
        dot = f" 0.1 0.1 0.1 rg {cls._circle_bezier(cx, cy, r * 0.55)} f" if selected else ""
        stream_str = f"q 1 w 0.3 0.3 0.3 RG {outer} S{dot} Q\n".encode("ascii")
        objects[ap_id] = (
            0,
            f"<< /Type /XObject /Subtype /Form /BBox [ 0 0 {w:.2f} {h:.2f} ] "
            f"/Length {len(stream_str)} >>\nstream\n".encode("ascii")
            + stream_str
            + b"\nendstream",
        )
        return ap_id

    @staticmethod
    def _ensure_page_font(
        page_body: bytes,
        objects: dict[int, tuple[int, bytes]],
        alias: str,
        font_id: int,
    ) -> bytes:
        res_ref = extract_ref(page_body, "Resources")
        if res_ref and res_ref in objects:
            r_gen, res_dict = objects[res_ref]
        else:
            res_dict = extract_inline_dict(page_body, "Resources") or b"<< >>"
            r_gen = 0

        font_ref = extract_ref(res_dict, "Font")
        if font_ref and font_ref in objects:
            f_gen, f_body = objects[font_ref]
            close_pos = f_body.rfind(b">>")
            if close_pos != -1:
                objects[font_ref] = (
                    f_gen,
                    f_body[:close_pos] + f" /{alias} {font_id} 0 R >>".encode("ascii"),
                )
        else:
            inline_f = extract_inline_dict(res_dict, "Font")
            if inline_f:
                close_pos = inline_f.rfind(b">>")
                new_f = inline_f[:close_pos] + f" /{alias} {font_id} 0 R >>".encode("ascii")
            else:
                new_f = f"<< /{alias} {font_id} 0 R >>".encode("ascii")
            res_dict = set_dict_entry(res_dict, "Font", new_f)

        if res_ref and res_ref in objects:
            objects[res_ref] = (r_gen, res_dict)
            return page_body
        return set_dict_entry(page_body, "Resources", res_dict)
