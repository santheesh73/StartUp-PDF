"""PDF Structural & Post-Operation Validation Service.

Verifies whether a PDF document opens cleanly, enumerates pages, maintains positive
page bounding boxes, preserves form/annotation structures when expected, and reports
transparent structural status without overclaiming full PDF/A conformance.
"""

from dataclasses import asdict, dataclass, field
from typing import Any

from app.engines.intelligence.inspector import PdfDocumentInspectionService
from app.engines.pdf_utils import PdfStructureError, validate_pdf_header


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
    """Performs structural validation checks on input or exported PDF bytes."""

    SCOPE = "structural_iso32000_heuristic"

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
        errors: list[str] = []
        warnings: list[str] = []

        # Check 1: Non-empty size
        file_size = len(content)
        if file_size < 32:
            msg = f"Document is unexpectedly empty or truncated ({file_size} bytes)."
            checks.append(ValidationCheckItem("non_empty_file", False, msg))
            errors.append(msg)
            return PdfValidationReport(
                isValid=False,
                validationScope=cls.SCOPE,
                pageCount=0,
                fileSizeBytes=file_size,
                isEncrypted=False,
                hasAcroForm=False,
                formFieldCount=0,
                annotationCount=0,
                checks=checks,
                errors=errors,
                warnings=warnings,
            )
        checks.append(
            ValidationCheckItem("non_empty_file", True, f"Valid byte length ({file_size} bytes).")
        )

        # Check 2: Magic %PDF- header
        try:
            ver = validate_pdf_header(content)
            checks.append(ValidationCheckItem("pdf_header", True, f"Valid header: {ver}"))
        except PdfStructureError as err:
            checks.append(ValidationCheckItem("pdf_header", False, str(err)))
            errors.append(str(err))
            return PdfValidationReport(
                isValid=False,
                validationScope=cls.SCOPE,
                pageCount=0,
                fileSizeBytes=file_size,
                isEncrypted=False,
                hasAcroForm=False,
                formFieldCount=0,
                annotationCount=0,
                checks=checks,
                errors=errors,
                warnings=warnings,
            )

        # Check 3: Structural open & page enumeration
        try:
            insp = PdfDocumentInspectionService.inspect(content)
        except Exception as err:
            msg = f"Failed to parse PDF catalog or page tree: {err}"
            checks.append(ValidationCheckItem("structure_parse", False, msg))
            errors.append(msg)
            return PdfValidationReport(
                isValid=False,
                validationScope=cls.SCOPE,
                pageCount=0,
                fileSizeBytes=file_size,
                isEncrypted=False,
                hasAcroForm=False,
                formFieldCount=0,
                annotationCount=0,
                checks=checks,
                errors=errors,
                warnings=warnings,
            )

        checks.append(
            ValidationCheckItem(
                "structure_parse",
                True,
                f"Document opens cleanly (PDF {insp.pdfVersion}).",
            )
        )
        warnings.extend(insp.warnings)

        # Check 4: Page count requirement
        if insp.pageCount < expected_min_pages:
            msg = f"Expected at least {expected_min_pages} page(s), found {insp.pageCount}."
            checks.append(ValidationCheckItem("page_enumeration", False, msg))
            errors.append(msg)
        else:
            checks.append(
                ValidationCheckItem(
                    "page_enumeration", True, f"Enumerated {insp.pageCount} valid page(s)."
                )
            )

        # Check 5: Page dimensions validity
        bad_dims = [p.pageNumber for p in insp.pages if p.width <= 0 or p.height <= 0]
        if bad_dims:
            msg = f"Invalid MediaBox dimensions detected on pages: {bad_dims}."
            checks.append(ValidationCheckItem("page_dimensions", False, msg))
            errors.append(msg)
        else:
            checks.append(
                ValidationCheckItem(
                    "page_dimensions",
                    True,
                    "All pages contain strictly positive MediaBox dimensions.",
                )
            )

        # Check 6: Trailer %%EOF presence
        if b"%%EOF" in content[-1024:]:
            checks.append(ValidationCheckItem("eof_marker", True, "Trailer %%EOF marker present."))
        else:
            msg = "Missing %%EOF marker near end of document."
            checks.append(ValidationCheckItem("eof_marker", False, msg))
            warnings.append(msg)

        # Check 7: Optional form preservation check
        if expected_min_form_fields is not None:
            ok_forms = insp.formFieldCount >= expected_min_form_fields
            msg = (
                f"Preserved {insp.formFieldCount} form field(s) "
                f"(expected >= {expected_min_form_fields})."
            )
            checks.append(ValidationCheckItem("form_preservation", ok_forms, msg))
            if not ok_forms:
                errors.append(msg)

        # Check 8: Optional annotation preservation check
        if expected_min_annotations is not None:
            ok_annots = insp.annotationCount >= expected_min_annotations
            msg = (
                f"Preserved {insp.annotationCount} annotation(s) "
                f"(expected >= {expected_min_annotations})."
            )
            checks.append(ValidationCheckItem("annotation_preservation", ok_annots, msg))
            if not ok_annots:
                errors.append(msg)

        is_valid = len(errors) == 0
        return PdfValidationReport(
            isValid=is_valid,
            validationScope=cls.SCOPE,
            pageCount=insp.pageCount,
            fileSizeBytes=file_size,
            isEncrypted=insp.isEncrypted,
            hasAcroForm=insp.hasAcroForm,
            formFieldCount=insp.formFieldCount,
            annotationCount=insp.annotationCount,
            checks=checks,
            errors=errors,
            warnings=warnings,
        )
