"""Checking that a PDF can be opened, read and displayed."""

from dataclasses import asdict, dataclass, field
from typing import Any

from app.engines.intelligence.inspector import PdfDocumentInspection, PdfDocumentInspectionService
from app.engines.pdf.document import ToolError, open_document
from app.engines.pdf.images import Renderer


@dataclass
class ValidationCheckItem:
    name: str
    passed: bool
    message: str


@dataclass
class PdfValidationReport:
    isValid: bool
    validationScope: str
    pageCount: int
    fileSizeBytes: int
    isEncrypted: bool
    hasAcroForm: bool
    formFieldCount: int
    annotationCount: int
    checks: list[ValidationCheckItem] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "isValid": self.isValid,
            "validationScope": self.validationScope,
            "pageCount": self.pageCount,
            "fileSizeBytes": self.fileSizeBytes,
            "isEncrypted": self.isEncrypted,
            "hasAcroForm": self.hasAcroForm,
            "formFieldCount": self.formFieldCount,
            "annotationCount": self.annotationCount,
            "checks": [asdict(c) for c in self.checks],
            "errors": self.errors,
            "warnings": self.warnings,
        }


class PdfValidationService:
    SCOPE = "structure_and_rendering"

    @classmethod
    def validate(
        cls,
        content: bytes,
        *,
        expected_min_pages: int = 1,
        expected_min_form_fields: int | None = None,
        expected_min_annotations: int | None = None,
    ) -> PdfValidationReport:
        checks: list[ValidationCheckItem] = []
        warnings: list[str] = []
        info: PdfDocumentInspection | None = None

        def check(name: str, passed: bool, good: str, bad: str) -> None:
            checks.append(ValidationCheckItem(name, passed, good if passed else bad))

        try:
            check("pdf_header", b"%PDF-" in content[:1024], "The file starts like a PDF.",
                  "The file does not start like a PDF.")
            info = PdfDocumentInspectionService.inspect(content)
            check("structure_parse", True, f"The file opens (PDF {info.pdfVersion}).", "")
        except ToolError as err:
            check("structure_parse", False, "", err.message)
        if info is not None:
            with open_document(content, allow_encrypted=True, allow_damaged=True) as pdf:
                problems = len(pdf.check_pdf_syntax()) + len(pdf.get_warnings())
            check("syntax", not problems, "The structure has no errors.",
                  f"The structure has {problems} error(s). Repair the file.")
            broken = []
            with Renderer(content) as renderer:
                for index in range(info.pageCount):
                    try:
                        renderer.image(index, 18)
                    except ToolError:
                        broken.append(str(index + 1))
            sizes = all(p.width > 0 and p.height > 0 for p in info.pages)
            check("page_dimensions", sizes, "All pages have a size.", "A page has no size.")
            check("display", not broken, "All pages can be displayed.",
                  f"These pages cannot be displayed: {', '.join(broken)}.")
            for name, expected, found in (
                ("page_enumeration", expected_min_pages, info.pageCount),
                ("form_fields", expected_min_form_fields, info.formFieldCount),
                ("annotations", expected_min_annotations, info.annotationCount),
            ):
                if expected is not None:
                    check(name, found >= expected, f"Found {found}.",
                          f"Found {found}, expected at least {expected}.")
            warnings = list(info.warnings)
        errors = [c.message for c in checks if not c.passed]
        return PdfValidationReport(
            isValid=not errors,
            validationScope=cls.SCOPE,
            pageCount=info.pageCount if info else 0,
            fileSizeBytes=len(content),
            isEncrypted=info.isEncrypted if info else False,
            hasAcroForm=info.hasAcroForm if info else False,
            formFieldCount=info.formFieldCount if info else 0,
            annotationCount=info.annotationCount if info else 0,
            checks=checks,
            errors=errors,
            warnings=warnings,
        )
