"""Sign PDF."""

import base64
import binascii
from pathlib import Path
from typing import Any

from app.engines.pdf.document import InvalidParameters, number, open_document
from app.engines.security.signatures import (
    DigitalSignatureOptions,
    PdfSignatureEngine,
    VisualSignatureOptions,
)


def visual_options(value: dict[str, Any]) -> VisualSignatureOptions:
    image = None
    if value.get("imageBase64"):
        encoded = str(value["imageBase64"])
        if encoded.startswith("data:"):
            encoded = encoded.split(",", 1)[-1]
        try:
            image = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as err:
            raise InvalidParameters("The signature image cannot be read.") from err
    return VisualSignatureOptions(
        pageNumber=int(number({"page": value.get("pageNumber") or value.get("page")},
                              "page", 1, 1, 100000)),
        x=number(value, "x", 72, 0, 20000),
        y=number(value, "y", 72, 0, 20000),
        width=number(value, "width", 160, 10, 20000),
        height=number(value, "height", 60, 8, 20000),
        signatureType=str(value.get("signatureType") or "typed"),
        signerName=str(value.get("signerName") or "")[:256],
        imageBytes=image,
    )


def sign(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    mode = parameters.get("mode") or "visual"
    if mode not in ("visual", "digital"):
        raise InvalidParameters("'mode' must be visual or digital.")
    given = parameters.get("visual") or parameters.get("visualSignature")
    if given is not None and not isinstance(given, dict):
        raise InvalidParameters("'visualSignature' must be an object.")
    name = str(parameters.get("signerName") or "").strip()[:256]
    visual = None
    if given or mode == "visual":
        visual = visual_options({"signerName": name, **(given or parameters)})
    content = inputs[0].read_bytes()
    warnings = []
    if mode == "digital":
        cert, key = parameters.get("certPem"), parameters.get("keyPem")
        if not name and not cert:
            raise InvalidParameters("Enter the name of the signer.")
        data = PdfSignatureEngine.sign_digitally(content, DigitalSignatureOptions(
            signerName=name or "Signer",
            reason=str(parameters.get("reason") or "")[:512] or None,
            location=str(parameters.get("location") or "")[:256] or None,
            contactInfo=str(parameters.get("contactInfo") or "")[:256] or None,
            certPemOrDer=str(cert).encode() if cert else None,
            keyPemOrDer=str(key).encode() if key else None,
            keyPassword=parameters.get("keyPassword"),
            visualSignature=visual,
        ))
        added = PdfSignatureEngine.verify_signatures(data).signatures[-1]
        verified = added.identityVerified
        if not verified:
            warnings.append(
                "Identity not verified. The signature shows that the document was not changed, "
                "but not who signed it."
            )
    else:
        assert visual is not None
        data = PdfSignatureEngine.sign_visually(content, visual)
        verified = False
        warnings.append("This is a visible signature only. It has no cryptographic protection.")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    with open_document(data) as pdf:
        count = len(pdf.pages)
    return {
        "pageCount": count, "signingMode": mode, "isDigitallySigned": mode == "digital",
        "identityVerified": verified,
        "identityStatus": "verified" if verified else "identity not verified",
        "warnings": warnings,
    }
