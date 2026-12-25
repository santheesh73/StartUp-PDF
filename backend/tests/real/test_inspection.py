"""Inspection, metadata, validation, analysis and accessibility on real files."""

import io

import pikepdf
import pytest

from app.engines.intelligence.inspector import PdfDocumentInspectionService
from app.engines.intelligence.metadata import PdfMetadataService
from app.engines.intelligence.validator import PdfValidationService
from app.engines.optimization import PdfAccessibilityEngine, PdfOptimizationAnalysisEngine
from app.engines.pdf.document import ToolError
from app.engines.security.inspection import PdfSecurityInspectionEngine
from tests.fixtures.real import ENCRYPTED, real

PAGES = {
    "report.pdf": 3, "embedded_font.pdf": None, "libreoffice.pdf": None, "inherited.pdf": None,
    "scan.pdf": None, "object_streams.pdf": None, "links.pdf": None, "tamil.pdf": None,
    "form.pdf": None, "attachment.pdf": None,
}


@pytest.mark.parametrize("name", PAGES)
def test_inspection_agrees_with_pikepdf(name: str) -> None:
    content = real(name).read_bytes()
    found = PdfDocumentInspectionService.inspect(content)
    with pikepdf.open(io.BytesIO(content)) as pdf:
        assert found.pageCount == len(pdf.pages) == (PAGES[name] or len(pdf.pages))
        assert found.isEncrypted is False
        assert found.hasAcroForm == ("/AcroForm" in pdf.Root)
        for page, info in zip(pdf.pages, found.pages, strict=True):
            box = [float(v) for v in page.cropbox]
            size = (box[2] - box[0], box[3] - box[1])
            assert (info.width, info.height) == pytest.approx(size, abs=0.01)
    assert PdfValidationService.validate(content).isValid


def test_scans_need_ocr_and_text_pages_do_not() -> None:
    scan = PdfDocumentInspectionService.inspect(real("scan.pdf").read_bytes())
    report = PdfDocumentInspectionService.inspect(real("report.pdf").read_bytes())
    assert all(p.needsOcr for p in scan.pages)
    assert not any(p.needsOcr for p in report.pages)


@pytest.mark.parametrize("name", ["truncated.pdf", "damaged_xref.pdf"])
def test_damage_is_reported(name: str) -> None:
    report = PdfValidationService.validate(real(name).read_bytes())
    assert not report.isValid and report.errors


@pytest.mark.parametrize("name", sorted(ENCRYPTED))
def test_protection_is_reported(name: str) -> None:
    content = real(name).read_bytes()
    try:
        found = PdfSecurityInspectionEngine.inspect_security(content)
        assert found.isEncrypted
    except ToolError as err:
        assert err.code == "PASSWORD_REQUIRED"


@pytest.mark.parametrize("name", ["report.pdf", "object_streams.pdf", "libreoffice.pdf"])
def test_metadata_is_changed_everywhere(name: str) -> None:
    title = "புதிய தலைப்பு & <new>"
    result = PdfMetadataService.update_metadata(real(name).read_bytes(), title=title)
    with pikepdf.open(io.BytesIO(result.outputBytes)) as pdf:
        assert str(pdf.docinfo.Title) == title
        with pdf.open_metadata() as xmp:
            assert xmp["dc:title"] == title
        assert not pdf.check_pdf_syntax()


def test_analysis_counts_and_saving_are_measured() -> None:
    content = real("report.pdf").read_bytes()
    found = PdfOptimizationAnalysisEngine.analyze(content)
    assert (found.pageCount, found.fileSizeBytes) == (3, len(content))
    assert found.imageCount == 1 and 0 < found.estimatedImageBytes < len(content)
    assert found.orphanObjectCount == 0
    for opportunity in found.opportunities:
        assert 0 < opportunity.estimatedSavingsBytes < len(content)


def test_accessibility_sees_the_tags_of_libreoffice() -> None:
    tagged = PdfAccessibilityEngine.inspect(real("libreoffice.pdf").read_bytes())
    plain = PdfAccessibilityEngine.inspect(real("report.pdf").read_bytes())
    assert tagged.isTagged and tagged.hasLanguage
    assert not plain.isTagged
    assert tagged.overallScore > plain.overallScore


def test_accessibility_repairs() -> None:
    content = real("form.pdf").read_bytes()
    before = PdfAccessibilityEngine.inspect(content)
    assert before.formFieldCount >= 3
    with pikepdf.open(io.BytesIO(content)) as pdf:
        name = str(pdf.Root.AcroForm.Fields[0].T)
    changed, applied, _ = PdfAccessibilityEngine.remediate(
        content, title="A form", language="ta", form_field_labels={name: "உங்கள் பெயர்"}
    )
    after = PdfAccessibilityEngine.inspect(changed)
    assert len(applied) == 3
    assert (after.title, after.language) == ("A form", "ta")


@pytest.mark.parametrize("change", [
    {"image_alt_texts": {"1": "A picture"}},
    {"form_field_labels": {"no such field": "Label"}},
    {"language": "not a language!"},
    {},
])
def test_accessibility_never_ignores_a_request(change: dict[str, object]) -> None:
    with pytest.raises(ToolError) as caught:
        PdfAccessibilityEngine.remediate(real("form.pdf").read_bytes(), **change)  # type: ignore
    assert caught.value.code == "INVALID_PARAMETERS"
