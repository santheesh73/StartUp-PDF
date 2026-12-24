"""Removing pages so that nothing of them stays in the file.

A bookmark, link or accessibility tag that points to a deleted page keeps the page and all
its content in the saved file. Pages are therefore emptied first, and then everything that
points to them is removed.
"""

from collections.abc import Callable, Iterable
from typing import Any

import pikepdf
from pikepdf import Array, Dictionary, Name, Pdf

Key = tuple[int, int]


def key(obj: Any) -> Key | None:
    """Identity of an indirect object, or None for a direct one."""
    gen = getattr(obj, "objgen", (0, 0))
    return gen if gen != (0, 0) else None


def purge_pages(pdf: Pdf, indices: Iterable[int]) -> None:
    """Delete pages (0-based) together with every trace of them."""
    doomed = sorted(set(indices), reverse=True)
    if not doomed:
        return
    pages = [pdf.pages[i].obj for i in doomed]
    gone = {k for k in map(key, pages) if k}
    widgets: set[Key] = set()
    parents: set[int] = set()
    for page in pages:
        if isinstance(page.get("/StructParents"), int):
            parents.add(int(page.StructParents))
        for annot in _items(page.get("/Annots")):
            if key(annot):
                widgets.add(key(annot))  # type: ignore[arg-type]
            if isinstance(annot, Dictionary) and isinstance(annot.get("/StructParent"), int):
                parents.add(int(annot.StructParent))
    targets = Targets(pdf, gone)

    _clean_outline(pdf, targets)
    _clean_links(pdf, targets, set(doomed))
    _clean_open_action(pdf, targets)
    _clean_fields(pdf, widgets)
    _clean_tags(pdf, gone, widgets, parents)
    _clean_names(pdf, targets)
    for name in ("/PageLabels", "/Threads", "/PieceInfo"):
        if name in pdf.Root:
            del pdf.Root[name]

    for page in pages:
        for name in list(page.keys()):
            del page[name]
    for index in doomed:
        del pdf.pages[index]
    for page_helper in pdf.pages:
        if "/B" in page_helper.obj:
            del page_helper.obj["/B"]
    # Pages often share one resource list, which would keep images of the deleted pages
    pdf.remove_unreferenced_resources()
    _clean_other_resources(pdf)
    _clean_replies(pdf)
    _clean_layers(pdf)


def _clean_other_resources(pdf: Pdf) -> None:
    """Also for patterns and marked content, and for files with errors that qpdf skips."""
    categories = ("/XObject", "/Pattern", "/Properties", "/Shading")
    for page in pdf.pages:
        resources = page.resources
        if not isinstance(resources, Dictionary) or not any(c in resources for c in categories):
            continue
        used = _used_names(page.obj, resources, page)
        if used is None:
            continue
        own = Dictionary(dict(resources.items()))
        for category in categories:
            if isinstance(entries := own.get(category), Dictionary):
                own[category] = Dictionary({k: v for k, v in entries.items() if k in used})
        page.obj.Resources = own


def _used_names(owner: Any, resources: Any, content: Any, depth: int = 0) -> set[str] | None:
    """Names in the content of a page, and of the forms on it that share its resources."""
    fonts = resources.get("/Font")
    for font in fonts.values() if isinstance(fonts, Dictionary) else []:
        if isinstance(font, Dictionary) and font.get("/Subtype") == Name.Type3:
            if "/Resources" not in font:
                return None  # Its letters may use anything on the page
    try:
        found = {
            str(operand) for instruction in pikepdf.parse_content_stream(content)
            for operand in instruction.operands if isinstance(operand, Name)
        }
    except (pikepdf.PdfError, TypeError, ValueError):
        return None  # Keep everything rather than damage the page
    forms = resources.get("/XObject")
    for name in list(found) if isinstance(forms, Dictionary) else []:
        form = forms.get(name)
        if isinstance(form, pikepdf.Stream) and form.get("/Subtype") == Name.Form:
            if "/Resources" not in form:
                inner = _used_names(form, resources, form, depth + 1) if depth < 10 else None
                if inner is None:
                    return None
                found |= inner
    return found


def _clean_replies(pdf: Pdf) -> None:
    """A comment can answer one on a deleted page, or belong to it."""
    remaining = {key(a) for page in pdf.pages for a in _items(page.obj.get("/Annots"))}
    for page in pdf.pages:
        for annot in _items(page.obj.get("/Annots")):
            if not isinstance(annot, Dictionary):
                continue
            for name in ("/IRT", "/Popup"):
                if name in annot and key(annot[name]) not in remaining:
                    del annot[name]
            if annot.get("/Subtype") == Name.Popup and key(annot.get("/Parent")) not in remaining:
                if "/Parent" in annot:
                    del annot["/Parent"]


def _clean_layers(pdf: Pdf) -> None:
    """Remove the names of layers that no remaining page uses."""
    layers = pdf.Root.get("/OCProperties")
    if not isinstance(layers, Dictionary):
        return
    used: set[Key] = set()
    seen: set[Key] = set()
    waiting = [value for page in pdf.pages for name, value in page.obj.items() if name != "/Parent"]
    waiting += [page.resources for page in pdf.pages if page.resources is not None]
    while waiting:
        obj = waiting.pop()
        if not isinstance(obj, (Dictionary, Array, pikepdf.Stream)):
            continue
        if identity := key(obj):
            if identity in seen:
                continue
            seen.add(identity)
        if isinstance(obj, Array):
            waiting += list(obj)
            continue
        if obj.get("/Type") == Name.OCG and identity:
            used.add(identity)
        if obj.get("/Type") != Name.Page:
            waiting += list(obj.values())

    def prune(value: Any, depth: int = 0) -> Any:
        """Drop unused layers from the lists, which can be nested."""
        if isinstance(value, Array):
            kept = [v for v in value if not (
                isinstance(v, Dictionary) and v.get("/Type") == Name.OCG and key(v) not in used
            )]
            return Array([prune(v, depth + 1) if depth < 30 else v for v in kept])
        if isinstance(value, Dictionary) and not key(value):
            return Dictionary({k: prune(v, depth + 1) for k, v in value.items()})
        return value

    for name, value in list(layers.items()):
        layers[name] = prune(value)
    if not len(layers.get("/OCGs", [])):
        del pdf.Root["/OCProperties"]


def _items(value: Any) -> list[Any]:
    return list(value) if isinstance(value, Array) else []


class Targets:
    """Decides whether a destination or action leads to a deleted page."""

    def __init__(self, pdf: Pdf, gone: set[Key]) -> None:
        self.gone = gone
        self.named: dict[bytes, Any] = {}
        old = pdf.Root.get("/Dests")
        if isinstance(old, Dictionary):
            self.named.update({str(k)[1:].encode(): v for k, v in old.items()})
        names = pdf.Root.get("/Names")
        if isinstance(names, Dictionary) and isinstance(names.get("/Dests"), Dictionary):
            for name, value in _name_tree(names.Dests):
                self.named[bytes(name)] = value

    def dest(self, value: Any) -> bool:
        if isinstance(value, pikepdf.String):
            value = self.named.get(bytes(value))
        elif isinstance(value, Name):
            value = self.named.get(str(value)[1:].encode())
        if isinstance(value, Dictionary):
            value = value.get("/D")
        return isinstance(value, Array) and len(value) > 0 and key(value[0]) in self.gone

    def action(self, value: Any) -> bool:
        if not isinstance(value, Dictionary):
            return False
        return value.get("/S") == Name.GoTo and self.dest(value.get("/D"))

    def item(self, obj: Any) -> bool:
        return self.dest(obj.get("/Dest")) or self.action(obj.get("/A"))


def _name_tree(node: Any, depth: int = 0) -> list[tuple[Any, Any]]:
    if depth > 50 or not isinstance(node, Dictionary):
        return []
    values = _items(node.get("/Names"))
    found = list(zip(values[::2], values[1::2], strict=False))
    for kid in _items(node.get("/Kids")):
        found += _name_tree(kid, depth + 1)
    return found


def _clean_names(pdf: Pdf, targets: Targets) -> None:
    old = pdf.Root.get("/Dests")
    if isinstance(old, Dictionary):
        for name in [k for k, v in old.items() if targets.dest(v)]:
            del old[name]
    names = pdf.Root.get("/Names")
    if isinstance(names, Dictionary) and isinstance(names.get("/Dests"), Dictionary):
        kept = [(n, v) for n, v in _name_tree(names.Dests) if not targets.dest(v)]
        kept.sort(key=lambda pair: bytes(pair[0]))
        if kept:
            names.Dests = pdf.make_indirect(
                Dictionary(Names=Array([x for pair in kept for x in pair]))
            )
        else:
            del names["/Dests"]


def _clean_outline(pdf: Pdf, targets: Targets) -> None:
    root = pdf.Root.get("/Outlines")
    if not isinstance(root, Dictionary):
        return
    seen: set[Key] = set()

    def children(parent: Any) -> list[Any]:
        """Surviving children. A removed item is replaced by its surviving children."""
        kept: list[Any] = []
        item = parent.get("/First")
        while isinstance(item, Dictionary) and key(item) and key(item) not in seen:
            seen.add(key(item))  # type: ignore[arg-type]
            following = item.get("/Next")
            below = children(item)
            if targets.item(item):
                for name in list(item.keys()):
                    del item[name]
                kept += below
            else:
                _link(item, below)
                kept.append(item)
            item = following
        return kept

    top = children(root)
    if top:
        _link(root, top)
    else:
        del pdf.Root["/Outlines"]


def _link(parent: Any, items: list[Any]) -> None:
    for name in ("/First", "/Last"):
        if name in parent:
            del parent[name]
    was_open = int(parent.get("/Count", 0)) >= 0
    if "/Count" in parent:
        del parent["/Count"]
    if not items:
        return
    for i, item in enumerate(items):
        for name in ("/Prev", "/Next"):
            if name in item:
                del item[name]
        item.Parent = parent
        if i:
            item.Prev = items[i - 1]
        if i + 1 < len(items):
            item.Next = items[i + 1]
    parent.First, parent.Last = items[0], items[-1]
    visible = len(items) + sum(max(0, int(i.get("/Count", 0))) for i in items)
    parent.Count = visible if was_open else -visible


def _clean_links(pdf: Pdf, targets: Targets, doomed: set[int]) -> None:
    for index, page in enumerate(pdf.pages):
        annots = page.obj.get("/Annots")
        if index in doomed or not isinstance(annots, Array):
            continue
        kept = [
            a for a in annots
            if not (isinstance(a, Dictionary) and (targets.item(a) or key(a.get("/P")) in
                                                   targets.gone))
        ]
        if len(kept) != len(annots):
            page.obj.Annots = Array(kept)


def _clean_open_action(pdf: Pdf, targets: Targets) -> None:
    value = pdf.Root.get("/OpenAction")
    if value is not None and (targets.dest(value) or targets.action(value)):
        del pdf.Root["/OpenAction"]


def _clean_fields(pdf: Pdf, widgets: set[Key]) -> None:
    """Remove form fields that only appeared on deleted pages, with their values."""
    form = pdf.Root.get("/AcroForm")
    if not isinstance(form, Dictionary):
        return
    removed: set[Key] = set()

    def survives(field: Any, depth: int) -> bool:
        if not isinstance(field, Dictionary) or depth > 50:
            return False
        if key(field) in widgets:
            return False
        kids = field.get("/Kids")
        if not isinstance(kids, Array) or len(kids) == 0:
            return True
        kept = [k for k in kids if survives(k, depth + 1)]
        if len(kept) != len(kids):
            field.Kids = Array(kept)
        return bool(kept)

    fields = _items(form.get("/Fields"))
    kept_fields = []
    for field in fields:
        if survives(field, 0):
            kept_fields.append(field)
        elif isinstance(field, Dictionary):
            if key(field):
                removed.add(key(field))  # type: ignore[arg-type]
            for name in list(field.keys()):
                del field[name]
    if len(kept_fields) != len(fields):
        if "/XFA" in form:  # A second copy of all field values
            del form["/XFA"]
        order = form.get("/CO")
        if isinstance(order, Array):
            form.CO = Array([f for f in order if key(f) not in removed | widgets])
    if kept_fields:
        form.Fields = Array(kept_fields)
    else:
        del pdf.Root["/AcroForm"]


def _clean_tags(pdf: Pdf, gone: set[Key], widgets: set[Key], parents: set[int]) -> None:
    """Remove accessibility tags of deleted pages. They can hold a copy of the page text."""
    root = pdf.Root.get("/StructTreeRoot")
    if not isinstance(root, Dictionary):
        return
    emptied: set[Key] = set()

    def on_deleted_page(kid: Any, page: Key | None) -> bool:
        if isinstance(kid, Dictionary):
            own = key(kid.get("/Pg")) if "/Pg" in kid else page
            return own in gone or key(kid.get("/Obj")) in widgets
        return page in gone

    def prune(node: Any, page: Key | None, depth: int) -> bool:
        """Return whether the element still describes something that remains."""
        page = key(node.get("/Pg")) if "/Pg" in node else page
        kids = node.get("/K")
        values = list(kids) if isinstance(kids, Array) else [] if kids is None else [kids]
        kept = []
        for kid in values:
            is_element = isinstance(kid, Dictionary) and "/S" in kid
            if is_element and depth < 400:
                if prune(kid, page, depth + 1):
                    kept.append(kid)
                else:
                    clear(kid)
            elif not is_element and not on_deleted_page(kid, page):
                kept.append(kid)
        if not kept and (values or page in gone):
            return False
        if len(kept) != len(values):
            node.K = Array(kept)
        if key(node.get("/Pg")) in gone:
            del node["/Pg"]
            # The text copy may describe the deleted part of the element
            for name in ("/ActualText", "/Alt", "/E", "/T"):
                if name in node:
                    del node[name]
        return True

    def clear(element: Any) -> None:
        if key(element):
            emptied.add(key(element))  # type: ignore[arg-type]
        for name in list(element.keys()):
            del element[name]

    if not prune(root, None, 0):
        clear(root)
        for name in ("/StructTreeRoot", "/MarkInfo"):
            if name in pdf.Root:
                del pdf.Root[name]
        return
    if "/ParentTree" in root:
        entries = [
            (int(n), v) for n, v in _number_tree(root.ParentTree)
            if int(n) not in parents and key(v) not in emptied
        ]
        entries.sort(key=lambda pair: pair[0])
        root.ParentTree = pdf.make_indirect(
            Dictionary(Nums=Array([x for pair in entries for x in pair]))
        )
    if "/IDTree" in root:
        kept_ids = [
            (n, v) for n, v in _name_tree(root.IDTree) if key(v) not in emptied
        ]
        root.IDTree = Dictionary(Names=Array([x for pair in kept_ids for x in pair]))


def _number_tree(node: Any, depth: int = 0) -> list[tuple[Any, Any]]:
    if depth > 50 or not isinstance(node, Dictionary):
        return []
    values = _items(node.get("/Nums"))
    found = list(zip(values[::2], values[1::2], strict=False))
    for kid in _items(node.get("/Kids")):
        found += _number_tree(kid, depth + 1)
    return found


def decoded_objects(pdf: Pdf, visit: Callable[[pikepdf.Object, bytes], None]) -> None:
    """Call `visit` with every object and its decompressed stream data."""
    for obj in pdf.objects:
        data = b""
        if isinstance(obj, pikepdf.Stream):
            try:
                data = obj.read_bytes()
            except pikepdf.PdfError:
                data = obj.read_raw_bytes()
        visit(obj, data)
