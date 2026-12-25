"""Protect PDF and Unlock PDF."""

import secrets
from pathlib import Path
from typing import Any

import pikepdf

from app.engines.pdf.document import (
    InvalidParameters,
    PasswordProblem,
    ToolError,
    open_document,
    save_document,
)

# Name in the request -> names in pikepdf. Everything is allowed unless it is set to false.
PERMISSIONS = {
    "canPrint": ("print_lowres", "print_highres"),
    "canPrintHighQuality": ("print_highres",),
    "canModify": ("modify_other",),
    "canCopy": ("extract",),
    "canAnnotate": ("modify_annotation",),
    "canFillForms": ("modify_form",),
    "canAssemble": ("modify_assembly",),
}


def _password(value: object, label: str) -> str:
    text = "" if value is None else str(value)
    if len(text.encode("utf-8", "surrogatepass")) > 127:
        raise InvalidParameters(f"The {label} is too long. Use at most 127 bytes.")
    return text


def _permissions(value: object) -> pikepdf.Permissions:
    if value is None:
        value = {}
    if not isinstance(value, dict) or not all(
        name in PERMISSIONS and isinstance(allowed, bool) for name, allowed in value.items()
    ):
        raise InvalidParameters(
            f"'permissions' may contain {', '.join(PERMISSIONS)} set to true or false."
        )
    denied = {n for name, allowed in value.items() if not allowed for n in PERMISSIONS[name]}
    # Screen readers must always be able to read the text
    return pikepdf.Permissions(**dict.fromkeys(denied, False), accessibility=True)


def protect(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    user = _password(parameters.get("password") or parameters.get("userPassword"), "password")
    owner = _password(parameters.get("ownerPassword"), "owner password")
    if not user:
        raise InvalidParameters("Enter a password.")
    allow = _permissions(parameters.get("permissions"))
    restricted = not all(allow)
    warnings = []
    if owner == user:
        if restricted:
            raise InvalidParameters("The owner password must differ from the password.")
    elif not owner:
        # With equal passwords everybody who opens the file would be its owner
        owner = secrets.token_urlsafe(32)
        if restricted:
            warnings.append(
                "No owner password was set, so the permissions cannot be changed later."
            )
    if restricted:
        warnings.append("Permissions depend on the PDF reader. Some readers ignore them.")
    with open_document(inputs[0]) as pdf:
        count = len(pdf.pages)
        save_document(
            pdf, output,
            pikepdf.Encryption(user=user, owner=owner, R=6, aes=True, metadata=True, allow=allow),
        )
    with open_document(output, user, allow_encrypted=True) as pdf:
        info = pdf.encryption
        if info.R != 6 or info.bits != 256 or len(pdf.pages) != count:
            output.unlink(missing_ok=True)
            raise ToolError("The file could not be protected.")
    return {
        "pageCount": count, "encrypted": True, "algorithm": "AES-256", "keyLength": 256,
        "permissions": {
            name: all(getattr(allow, n) for n in names) for name, names in PERMISSIONS.items()
        },
        "warnings": warnings,
    }


def unlock(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    password = str(parameters.get("password") or "")
    with open_document(inputs[0], password, allow_encrypted=True) as pdf:
        if not pdf.is_encrypted:
            raise ToolError("This PDF is not protected.", "NOT_ENCRYPTED")
        if not password:
            raise PasswordProblem("This PDF is protected. Enter its password.")
        save_document(pdf, output)
        return {"pageCount": len(pdf.pages), "unlocked": True, "wasEncrypted": True}
