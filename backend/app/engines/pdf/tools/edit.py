"""Edit PDF and PDF Forms."""

from pathlib import Path
from typing import Any

from app.engines.editing.editor import PdfEditingEngine
from app.engines.forms.acroform import PdfFormEngine


def _write(output: Path, content: bytes) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(content)


def edit(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    result = PdfEditingEngine.apply_edits(
        inputs[0].read_bytes(), parameters.get("operations") or []
    )
    _write(output, result.outputBytes)
    return {
        "pageCount": result.pageCount,
        "appliedOperations": result.appliedOperationsCount,
        "overlaysCount": result.overlayOperationsCount,
        "annotationsCount": result.annotationsAddedCount,
        "warnings": result.warnings,
    }


def fill_form(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    values: Any = {}
    for name in ("fieldValues", "formValues", "fields"):
        values = values or parameters.get(name) or {}
    result = PdfFormEngine.fill_forms(
        inputs[0].read_bytes(), values, flatten=bool(parameters.get("flatten", False))
    )
    _write(output, result.outputBytes)
    return {
        "pageCount": result.pageCount,
        "fieldsUpdated": result.updatedFieldsCount,
        "isFlattened": result.flattened,
        "fieldsRemaining": result.fieldsRemaining,
        "warnings": result.warnings,
    }
