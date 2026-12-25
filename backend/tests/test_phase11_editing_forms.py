"""Comprehensive Phase 11 Test Suite.

Covers:
1. Document Intelligence (Inspection, Page Analysis, Validation, Metadata Editing).
2. AcroForm Form Detection, Validation, Appearance Generation & Explicit Flattening.
3. PDF Content Editing (Text, Shapes, Images, Annotations, Coordinate Normalization on Rotations).
4. FastAPI Endpoints (/api/v1/documents/*) and Async Job Processing.
"""

import io
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.deps import get_storage
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.editing.editor import PdfEditError, PdfEditingEngine
from app.engines.forms.acroform import PdfFormEngine
from app.engines.intelligence.inspector import PdfDocumentInspectionService
from app.engines.intelligence.metadata import PdfMetadataService
from app.engines.intelligence.validator import PdfValidationService
from app.main import app
from app.storage.local_storage import LocalStorage
from tests.fixtures.reading import text_of
from tests.fixtures.writer import serialize_pdf


def _make_minimal_pdf(pages: int = 1, rotation: int = 0, title: str = "Test Doc") -> bytes:
    """Generate a clean synthetic ISO 32000-1 compliant multi-page PDF."""
    objects: dict[int, tuple[int, bytes]] = {}

    # 1. Info dictionary
    objects[1] = (
        0,
        f"<< /Title ({title}) /Author (Test Author) /Creator (StartupPdfEngine) "
        f"/CreationDate (D:20261111120000Z) >>".encode("ascii"),
    )

    # 2. Pages root
    page_ids = list(range(3, 3 + pages))
    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[2] = (
        0,
        f"<< /Type /Pages /Kids [ {kids_str} ] /Count {pages} >>".encode("ascii"),
    )

    # Content stream for pages
    content_id = 3 + pages
    stream_data = b"BT /F1 12 Tf 50 700 Td (Hello Startup-PDF Phase 11) Tj ET"
    objects[content_id] = (
        0,
        f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
        + stream_data
        + b"\nendstream",
    )

    # Font dictionary
    font_id = content_id + 1
    objects[font_id] = (
        0,
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    )

    # Generate page objects
    rot_str = f" /Rotate {rotation}" if rotation else ""
    for pid in page_ids:
        objects[pid] = (
            0,
            f"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ]{rot_str} "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode("ascii"),
        )

    # Catalog
    catalog_id = font_id + 1
    objects[catalog_id] = (
        0,
        b"<< /Type /Catalog /Pages 2 0 R >>",
    )

    return serialize_pdf(objects, catalog_id=catalog_id, info_id=1)


def _make_pdf_with_form() -> bytes:
    """Generate a synthetic PDF containing an AcroForm with text, checkbox, and dropdown fields."""
    objects: dict[int, tuple[int, bytes]] = {}

    objects[1] = (
        0,
        b"<< /Title (Form Document) /Author (Form Author) >>",
    )

    # Page 1
    objects[2] = (
        0,
        b"<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>",
    )

    # Font
    objects[4] = (
        0,
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    )

    # Text Field
    objects[5] = (
        0,
        b"<< /Type /Annot /Subtype /Widget /FT /Tx /T (fullName) /V (Alice Smith) "
        b"/Rect [ 100 650 300 680 ] /P 3 0 R /F 4 >>",
    )

    # Checkbox Field
    objects[6] = (
        0,
        b"<< /Type /Annot /Subtype /Widget /FT /Btn /T (subscribe) /V /Yes /AS /Yes "
        b"/Rect [ 100 600 120 620 ] /P 3 0 R /F 4 "
        b"/AP << /N << /Yes 7 0 R /Off 8 0 R >> >> >>",
    )

    # Checkbox appearances
    objects[7] = (
        0,
        b"<< /Type /XObject /Subtype /Form /BBox [ 0 0 20 20 ] /Length 12 >>\n"
        b"stream\nq 0 0 re f Q\nendstream",
    )
    objects[8] = (
        0,
        b"<< /Type /XObject /Subtype /Form /BBox [ 0 0 20 20 ] /Length 0 >>\nstream\n\nendstream",
    )

    # Dropdown Field
    objects[9] = (
        0,
        b"<< /Type /Annot /Subtype /Widget /FT /Ch /Ff 131072 /T (role) /V (Engineer) "
        b"/Opt [ (Designer) (Engineer) (Manager) ] /Rect [ 100 550 250 580 ] /P 3 0 R /F 4 >>",
    )

    # Page object with Annots linking the 3 widgets
    objects[3] = (
        0,
        b"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] "
        b"/Resources << /Font << /Helv 4 0 R >> >> "
        b"/Annots [ 5 0 R 6 0 R 9 0 R ] >>",
    )

    # Catalog with AcroForm
    objects[10] = (
        0,
        b"<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [ 5 0 R 6 0 R 9 0 R ] "
        b"/DA (/Helv 10 Tf 0 g) >> >>",
    )

    return serialize_pdf(objects, catalog_id=10, info_id=1)


def _make_test_image_bytes(format_name: str = "PNG") -> bytes:
    """Generate in-memory test image bytes."""
    img = Image.new("RGB", (64, 64), color=(255, 100, 50))
    buf = io.BytesIO()
    img.save(buf, format=format_name)
    return buf.getvalue()


# ==============================================================================
# 1. Document Intelligence Unit Tests
# ==============================================================================

def test_document_inspection_service_basic():
    pdf_bytes = _make_minimal_pdf(pages=2, rotation=90, title="Inspection Sample")
    insp = PdfDocumentInspectionService.inspect(pdf_bytes)

    assert insp.pageCount == 2
    assert insp.isEncrypted is False
    assert insp.metadata.get("title") == "Inspection Sample"
    assert insp.metadata.get("author") == "Test Author"
    assert "Helvetica" in insp.embeddedFonts
    assert len(insp.pages) == 2

    p1 = insp.pages[0]
    assert p1.pageNumber == 1
    assert p1.rotation == 90
    assert p1.width == 612.0
    assert p1.height == 792.0
    assert p1.effectiveWidth == 792.0
    assert p1.effectiveHeight == 612.0
    assert p1.hasExtractableText is True
    assert p1.appearsScanned is False
    assert p1.needsOcr is False


def test_document_validation_valid():
    pdf_bytes = _make_minimal_pdf(pages=1)
    report = PdfValidationService.validate(pdf_bytes)

    assert report.isValid is True
    assert report.pageCount == 1
    assert len(report.errors) == 0
    check_names = [c.name for c in report.checks]
    assert "pdf_header" in check_names
    assert "structure_parse" in check_names
    assert "page_enumeration" in check_names
    assert "page_dimensions" in check_names


def test_document_validation_malformed():
    corrupted = (
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< >>\nstartxref\n9999\n%%EOF\n"
    )
    report = PdfValidationService.validate(corrupted)
    assert report.isValid is False
    assert len(report.errors) > 0


def test_metadata_service_edit_and_preserve():
    pdf_bytes = _make_minimal_pdf(title="Original Title")
    edit_res = PdfMetadataService.update_metadata(
        pdf_bytes,
        title="Updated Brand New Title",
        author="New Author",
        subject="Privacy PDF",
        keywords="security, pdf, offline",
    )

    assert edit_res.pageCount == 1
    assert edit_res.previousMetadata.get("title") == "Original Title"
    assert edit_res.updatedMetadata.get("title") == "Updated Brand New Title"
    assert edit_res.updatedMetadata.get("author") == "New Author"
    assert edit_res.updatedMetadata.get("subject") == "Privacy PDF"
    assert edit_res.updatedMetadata.get("keywords") == "security, pdf, offline"

    # Reinspect the modified output to prove persistence
    re_insp = PdfDocumentInspectionService.inspect(edit_res.outputBytes)
    assert re_insp.metadata.get("title") == "Updated Brand New Title"
    assert re_insp.metadata.get("author") == "New Author"
    # Verify unrelated metadata (/Creator) was preserved
    assert re_insp.metadata.get("creator") == "StartupPdfEngine"


# ==============================================================================
# 2. AcroForm Form Inspection, Filling & Flattening Tests
# ==============================================================================

def test_form_inspection():
    form_pdf = _make_pdf_with_form()
    res = PdfFormEngine.inspect_forms(form_pdf)

    assert res.hasAcroForm is True
    assert res.hasXfa is False
    assert res.fieldCount == 3

    fields_by_name = {f.name: f for f in res.fields}
    assert "fullName" in fields_by_name
    assert fields_by_name["fullName"].fieldType == "text"
    assert fields_by_name["fullName"].value == "Alice Smith"

    assert "subscribe" in fields_by_name
    assert fields_by_name["subscribe"].fieldType == "checkbox"
    assert fields_by_name["subscribe"].value is True

    assert "role" in fields_by_name
    assert fields_by_name["role"].fieldType == "dropdown"
    assert fields_by_name["role"].value == "Engineer"
    assert "Designer" in fields_by_name["role"].options


def test_form_fill_values():
    form_pdf = _make_pdf_with_form()
    fill_res = PdfFormEngine.fill_forms(
        form_pdf,
        field_values={"fullName": "Bob Jones", "subscribe": False, "role": "Manager"},
        flatten=False,
    )

    assert fill_res.updatedFieldsCount >= 2
    assert fill_res.flattened is False

    # Reinspect filled form to verify updated values and appearances
    re_insp = PdfFormEngine.inspect_forms(fill_res.outputBytes)
    fields_by_name = {f.name: f for f in re_insp.fields}
    assert fields_by_name["fullName"].value == "Bob Jones"
    assert fields_by_name["subscribe"].value is False
    assert fields_by_name["role"].value == "Manager"


def test_form_flattening():
    form_pdf = _make_pdf_with_form()
    flat_res = PdfFormEngine.fill_forms(
        form_pdf,
        field_values={"fullName": "Flattened User"},
        flatten=True,
    )

    assert flat_res.flattened is True
    assert flat_res.fieldsRemaining == 0

    # Re-inspect to confirm AcroForm and widgets stripped
    re_insp = PdfFormEngine.inspect_forms(flat_res.outputBytes)
    assert re_insp.hasAcroForm is False
    assert re_insp.fieldCount == 0

    # Ensure document remains completely openable and valid
    val = PdfValidationService.validate(flat_res.outputBytes)
    assert val.isValid is True


# ==============================================================================
# 3. PDF Content Editing Engine Tests
# ==============================================================================

def test_edit_pdf_text_overlay():
    pdf_bytes = _make_minimal_pdf(pages=1)
    operations = [
        {
            "type": "text",
            "pageNumber": 1,
            "text": "CONFIDENTIAL DOCUMENT",
            "x": 100,
            "y": 150,
            "fontSize": 18,
            "fontVariant": "bold",
            "color": "#DC2626",
            "opacity": 0.9,
        }
    ]

    res = PdfEditingEngine.apply_edits(pdf_bytes, operations)
    assert res.appliedOperationsCount == 1
    assert res.overlayOperationsCount == 1
    assert res.pageCount == 1

    # Validate output
    val = PdfValidationService.validate(res.outputBytes)
    assert val.isValid is True
    assert "CONFIDENTIAL DOCUMENT" in text_of(res.outputBytes)


def test_edit_pdf_shapes_and_annotations():
    pdf_bytes = _make_minimal_pdf(pages=1)
    operations = [
        {
            "type": "rectangle",
            "pageNumber": 1,
            "x": 50,
            "y": 50,
            "width": 200,
            "height": 100,
            "strokeColor": "#2563EB",
            "fillColor": "#DBEAFE",
            "strokeWidth": 2.0,
            "opacity": 0.8,
            "asAnnotation": True,
        },
        {
            "type": "circle",
            "pageNumber": 1,
            "x": 300,
            "y": 50,
            "width": 80,
            "height": 80,
            "strokeColor": "#16A34A",
            "strokeWidth": 1.5,
        },
        {
            "type": "highlight",
            "pageNumber": 1,
            "x": 50,
            "y": 200,
            "width": 150,
            "height": 20,
            "color": "#FDE047",
            "opacity": 0.5,
        },
        {
            "type": "freehand",
            "pageNumber": 1,
            "points": [[100, 300], [120, 310], [150, 330], [200, 360]],
            "strokeColor": "#7C3AED",
            "strokeWidth": 3.0,
        },
    ]

    res = PdfEditingEngine.apply_edits(pdf_bytes, operations)
    assert res.appliedOperationsCount == 4
    assert res.annotationsAddedCount >= 2

    val = PdfValidationService.validate(res.outputBytes)
    assert val.isValid is True


def test_edit_pdf_image_embed():
    pdf_bytes = _make_minimal_pdf(pages=1)
    img_bytes = _make_test_image_bytes("PNG")

    operations = [
        {
            "type": "image",
            "pageNumber": 1,
            "imageBytes": img_bytes,
            "x": 100,
            "y": 400,
            "width": 128,
            "height": 128,
            "preserveAspectRatio": True,
        }
    ]

    res = PdfEditingEngine.apply_edits(pdf_bytes, operations)
    assert res.appliedOperationsCount == 1

    insp = PdfDocumentInspectionService.inspect(res.outputBytes)
    assert insp.embeddedImageCount >= 1
    assert insp.pages[0].hasImages is True


def test_edit_pdf_rotated_page_coordinates():
    # 90 degree rotated page
    pdf_bytes = _make_minimal_pdf(pages=1, rotation=90)
    operations = [
        {
            "type": "text",
            "pageNumber": 1,
            "text": "Rotated Header",
            "x": 40,
            "y": 40,
            "coordinateSpace": "visual_top_left",
        }
    ]

    res = PdfEditingEngine.apply_edits(pdf_bytes, operations)
    assert res.appliedOperationsCount == 1

    val = PdfValidationService.validate(res.outputBytes)
    assert val.isValid is True


def test_edit_pdf_invalid_page_bounds():
    pdf_bytes = _make_minimal_pdf(pages=1)
    operations = [
        {
            "type": "text",
            "pageNumber": 999,  # Out of bounds
            "text": "Ghost Text",
        }
    ]

    with pytest.raises(PdfEditError, match="invalid page"):
        PdfEditingEngine.apply_edits(pdf_bytes, operations)


# ==============================================================================
# 4. StandardPdfEngine Integration Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_standard_engine_edit_pdf(tmp_path: Path):
    engine = StandardPdfEngine()
    in_pdf = tmp_path / "input.pdf"
    out_pdf = tmp_path / "output.pdf"
    in_pdf.write_bytes(_make_minimal_pdf(pages=1))

    params = {
        "operations": [
            {
                "type": "text",
                "pageNumber": 1,
                "text": "Engine Edited",
                "x": 50,
                "y": 50,
            }
        ]
    }

    res = await engine.process_job("edit-pdf", [str(in_pdf)], str(out_pdf), params)
    assert res["toolId"] == "edit-pdf"
    assert res["appliedOperations"] == 1
    assert out_pdf.exists()
    assert out_pdf.stat().st_size > 0


@pytest.mark.asyncio
async def test_standard_engine_pdf_forms(tmp_path: Path):
    engine = StandardPdfEngine()
    in_pdf = tmp_path / "form_in.pdf"
    out_pdf = tmp_path / "form_out.pdf"
    in_pdf.write_bytes(_make_pdf_with_form())

    params = {
        "fieldValues": {"fullName": "Integration Form User"},
        "flatten": True,
    }

    res = await engine.process_job("pdf-forms", [str(in_pdf)], str(out_pdf), params)
    assert res["toolId"] == "pdf-forms"
    assert res["isFlattened"] is True
    assert out_pdf.exists()


# ==============================================================================
# 5. FastAPI Endpoints (/api/v1/documents/*) Integration Tests
# ==============================================================================

@pytest.fixture
def client_and_storage(tmp_path: Path):
    storage = LocalStorage(base_dir=tmp_path / "storage")
    app.dependency_overrides[get_storage] = lambda: storage
    client = TestClient(app)
    yield client, storage
    app.dependency_overrides.clear()


def test_api_inspect_document(client_and_storage):
    client, storage = client_and_storage
    file_id = uuid4()
    pdf_bytes = _make_minimal_pdf(pages=2, title="API Inspection")
    storage.save_upload(file_id, "test.pdf", pdf_bytes)

    resp = client.post("/api/v1/documents/inspect", json={"fileId": str(file_id)})
    assert resp.status_code == 200
    data = resp.json()
    assert data["pageCount"] == 2
    assert data["metadata"]["title"] == "API Inspection"
    assert len(data["pages"]) == 2


def test_api_validate_document(client_and_storage):
    client, storage = client_and_storage
    file_id = uuid4()
    storage.save_upload(file_id, "test.pdf", _make_minimal_pdf(pages=1))

    resp = client.post("/api/v1/documents/validate", json={"fileId": str(file_id)})
    assert resp.status_code == 200
    data = resp.json()
    assert data["isValid"] is True
    assert data["pageCount"] == 1


def test_api_forms_inspect(client_and_storage):
    client, storage = client_and_storage
    file_id = uuid4()
    storage.save_upload(file_id, "form.pdf", _make_pdf_with_form())

    resp = client.post("/api/v1/documents/forms/inspect", json={"fileId": str(file_id)})
    assert resp.status_code == 200
    data = resp.json()
    assert data["hasAcroForm"] is True
    assert data["fieldCount"] == 3


def test_api_metadata_update(client_and_storage):
    client, storage = client_and_storage
    file_id = uuid4()
    storage.save_upload(file_id, "doc.pdf", _make_minimal_pdf(title="Old Title"))

    payload = {
        "fileId": str(file_id),
        "title": "API Brand New Title",
        "author": "New API Author",
    }
    resp = client.post("/api/v1/documents/metadata", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["updatedMetadata"]["title"] == "API Brand New Title"
    assert data["updatedMetadata"]["author"] == "New API Author"
    assert "downloadUrl" in data


def test_api_edit_capabilities(client_and_storage):
    client, storage = client_and_storage
    file_id = uuid4()
    storage.save_upload(file_id, "doc.pdf", _make_minimal_pdf(pages=1))

    resp = client.get(f"/api/v1/documents/edit/capabilities?fileId={file_id}&pageNumber=1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["pageNumber"] == 1
    assert data["nativeTextReflowSupported"] is False
    assert data["overlayEditingSupported"] is True
