"""Opening and saving PDF files, and the errors every tool reports."""

import io
from pathlib import Path
from typing import Any

import pikepdf
from pikepdf import Array, Dictionary, Pdf

from app.core.config import settings


class ToolError(ValueError):
    """A tool could not do its job. The code and message are safe to show to the user."""

    default_code = "PROCESSING_FAILED"

    def __init__(
        self,
        message: str,
        code: str | None = None,
        details: dict[str, object] | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.details = details or {}
        self.retryable = retryable

    def __reduce__(self) -> tuple[object, ...]:
        # Errors travel from the worker's child process back to the worker
        return type(self), (self.message, self.code, self.details, self.retryable)


class InvalidParameters(ToolError):
    default_code = "INVALID_PARAMETERS"


class InvalidPdf(ToolError):
    default_code = "INVALID_PDF"


class PasswordProblem(ToolError):
    default_code = "PASSWORD_REQUIRED"


def open_document(
    source: Path | str | bytes,
    password: str | None = None,
    *,
    allow_encrypted: bool = False,
    check_pages: bool = True,
    allow_damaged: bool = False,
) -> Pdf:
    """Open a PDF for processing.

    Encrypted files are refused, even if they open without a password, because saving
    them would silently drop their protection. Unlock and the inspection pages ask for
    them with `allow_encrypted`.

    Files that lost page contents are refused too, because the result would have blank
    pages. Repair and the inspection pages use `allow_damaged`.
    """
    stream = io.BytesIO(source) if isinstance(source, bytes) else source
    try:
        pdf = pikepdf.open(stream, password=password or "")
    except pikepdf.PasswordError as err:
        if password:
            raise PasswordProblem("The password is not correct.", "WRONG_PASSWORD") from err
        raise PasswordProblem("This PDF is protected. Enter its password.") from err
    except (pikepdf.PdfError, OSError, ValueError) as err:
        raise InvalidPdf("The file is not a readable PDF.") from err
    try:
        if pdf.is_encrypted and not allow_encrypted:
            raise PasswordProblem("This PDF is protected. Unlock it first.")
        if check_pages:
            check_page_count(pdf)
            if not allow_damaged and has_lost_contents(pdf, source):
                raise InvalidPdf("The file is damaged and parts are missing. Repair it first.")
    except Exception:
        pdf.close()
        raise
    return pdf


def names_page_contents(source: Path | str | bytes) -> bool:
    """Whether any page of the file had contents, even if damage has cut them off."""
    data = source if isinstance(source, bytes) else Path(source).read_bytes()
    return b"/Contents" in data or b"/ObjStm" in data


def has_lost_contents(pdf: Pdf, source: Path | str | bytes) -> bool:
    """Whether damage has made a page or a part of it disappear."""
    empty = 0
    for page in pdf.pages:
        contents = page.obj.get("/Contents")  # Reading it also finds damage
        parts = list(contents) if isinstance(contents, Array) else [contents]
        empty += not any(isinstance(part, pikepdf.Stream) for part in parts)
    warnings = pdf.get_warnings()
    if any("treating stream as empty" in str(w) for w in warnings):
        return True
    return bool(warnings) and empty > 0 and names_page_contents(source)


def dictionaries(pdf: Pdf) -> list[Any]:
    """All dictionaries in the file, including those nested in other objects."""
    found: list[Any] = []

    def visit(obj: Any, depth: int) -> None:
        if depth > 40:
            return
        if isinstance(obj, (Dictionary, pikepdf.Stream)):
            found.append(obj)
            children = list(obj.values())
        elif isinstance(obj, Array):
            children = list(obj)
        else:
            return
        for child in children:
            if isinstance(child, (Dictionary, Array)) and not child.is_indirect:
                visit(child, depth + 1)

    for obj in pdf.objects:
        visit(obj, 0)
    return found


def check_page_count(pdf: Pdf) -> int:
    try:
        count = len(pdf.pages)
    except (pikepdf.PdfError, ValueError, TypeError, AttributeError, KeyError) as err:
        raise InvalidPdf("The PDF has no readable pages.") from err
    if count == 0:
        raise InvalidPdf("The PDF has no pages.")
    if count > settings.MAX_PAGES_PER_JOB:
        raise ToolError(
            f"The PDF has {count} pages. The limit is {settings.MAX_PAGES_PER_JOB}.",
            "TOO_MANY_PAGES",
            {"pageCount": count, "maxPages": settings.MAX_PAGES_PER_JOB},
        )
    return count


def save_document(pdf: Pdf, output: Path, encryption: pikepdf.Encryption | None = None) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    complete_trailer(pdf)
    pdf.save(output, encryption=encryption or False)


def complete_trailer(pdf: Pdf) -> None:
    """qpdf writes the size only if the file had one, which damaged files may lack."""
    if "/Size" not in pdf.trailer:
        pdf.trailer["/Size"] = 1


def document_bytes(pdf: Pdf, encryption: pikepdf.Encryption | None = None) -> bytes:
    buffer = io.BytesIO()
    complete_trailer(pdf)
    pdf.save(buffer, encryption=encryption or False)
    return buffer.getvalue()


def number(
    parameters: dict[str, object], name: str, default: float, low: float, high: float
) -> float:
    """Read a numeric parameter and refuse values outside its range."""
    value = parameters.get(name)
    if value is None or value == "":
        return default
    try:
        result = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as err:
        raise InvalidParameters(f"'{name}' must be a number.") from err
    if not low <= result <= high:
        raise InvalidParameters(f"'{name}' must be between {low:g} and {high:g}.")
    return result
