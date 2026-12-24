"""Reporting what a PDF contains that matters for security."""

from dataclasses import dataclass
from typing import Any

import pikepdf
from pikepdf import Array, Dictionary, Name

from app.engines.pdf.document import ToolError, open_document
from app.engines.pdf.find import decode
from app.engines.security.signatures import PdfSignatureEngine, SignatureVerificationResult


class SecurityInspectionError(ToolError):
    """The security inspection could not read the document."""


@dataclass
class DecodedPermissions:
    canPrint: bool
    canModify: bool
    canCopy: bool
    canAnnotate: bool
    canFillForms: bool
    canExtractAccessibility: bool
    canAssemble: bool
    canPrintHighQuality: bool


@dataclass
class ActiveContentIndicators:
    hasJavascript: bool
    javascriptActionCount: int
    hasLaunchActions: bool
    launchActionCount: int
    hasEmbeddedFiles: bool
    embeddedFileCount: int
    hasExternalUris: bool
    externalUriCount: int
    externalUris: list[str]
    hasOpenAction: bool


@dataclass
class SecurityRiskIndicator:
    severity: str  # "high", "medium", "low", "info"
    title: str
    description: str


@dataclass
class DocumentSecurityReport:
    isEncrypted: bool
    encryptionAlgorithm: str | None
    keyLengthBits: int | None
    permissions: DecodedPermissions
    totalSignatures: int
    signatures: list[SignatureVerificationResult]
    activeContent: ActiveContentIndicators
    riskIndicators: list[SecurityRiskIndicator]
    isSafeVerdict: bool
    summary: str


class PdfSecurityInspectionEngine:
    """Reports protection, signatures and active content. Nothing in the file is executed."""

    @staticmethod
    def decode_permissions_mask(p_val: int) -> DecodedPermissions:
        """Decode ISO 32000-1 32-bit /P permissions integer into capability flags."""
        p_mask = p_val & 0xFFFFFFFF
        return DecodedPermissions(
            canPrint=bool(p_mask & (1 << 2)),
            canModify=bool(p_mask & (1 << 3)),
            canCopy=bool(p_mask & (1 << 4)),
            canAnnotate=bool(p_mask & (1 << 5)),
            canFillForms=bool(p_mask & (1 << 8)),
            canExtractAccessibility=bool(p_mask & (1 << 9)),
            canAssemble=bool(p_mask & (1 << 10)),
            canPrintHighQuality=bool(p_mask & (1 << 11) or p_mask & (1 << 12)),
        )

    @classmethod
    def inspect_security(cls, pdf_bytes: bytes) -> DocumentSecurityReport:
        scripts = launches = files = 0
        links: list[str] = []
        link_count = 0
        with open_document(pdf_bytes, allow_encrypted=True, check_pages=False) as pdf:
            encrypted = pdf.is_encrypted
            algorithm, bits, mask = None, None, -4
            if encrypted:
                info: Any = pdf.encryption
                bits, mask = int(info.bits), int(info.P)
                method = str(getattr(info.stream_method, "name", info.stream_method)).lower()
                algorithm = {"aesv3": "AES-256", "aesv2": "AES-128", "aes": "AES-128"}.get(
                    method, f"RC4 ({bits} bit)"
                )
            has_open_action = "/OpenAction" in pdf.Root
            for found in _dictionaries(pdf):
                action = found.get("/S")
                scripts += action == Name.JavaScript or ("/JS" in found and action is None)
                launches += action == Name.Launch
                files += isinstance(found.get("/EF"), Dictionary)
                if action == Name.URI and isinstance(found.get("/URI"), pikepdf.String):
                    link_count += 1
                    link = decode(found.URI)
                    if link not in links and len(links) < 20:
                        links.append(link)
        permissions = cls.decode_permissions_mask(mask)
        signatures = PdfSignatureEngine.verify_signatures(pdf_bytes)

        risks: list[SecurityRiskIndicator] = []
        if launches:
            risks.append(SecurityRiskIndicator(
                "high", "Starts other programs",
                "The document asks the PDF reader to start a program. Check who sent it.",
            ))
        if scripts:
            risks.append(SecurityRiskIndicator(
                "medium", "Contains JavaScript",
                f"The document has {scripts} script(s). They were not run here, but some "
                "readers run them.",
            ))
        if files:
            risks.append(SecurityRiskIndicator(
                "medium", "Contains attached files",
                f"The document has {files} attached file(s). They were not checked.",
            ))
        if link_count:
            risks.append(SecurityRiskIndicator(
                "low", "Contains web links",
                f"The document has {link_count} link(s) to other addresses.",
            ))
        if signatures.hasTamperedSignatures:
            risks.append(SecurityRiskIndicator(
                "high", "Changed after signing",
                "At least one digital signature does not match the document.",
            ))
        if signatures.hasExpiredCertificates:
            risks.append(SecurityRiskIndicator(
                "medium", "Expired certificate",
                "At least one signature uses a certificate that is not valid today.",
            ))
        if encrypted and not permissions.canModify:
            risks.append(SecurityRiskIndicator(
                "info", "Editing is restricted", "The owner does not allow changes.",
            ))
        safe = not (launches or scripts or signatures.hasTamperedSignatures)
        if not risks:
            risks.append(SecurityRiskIndicator(
                "info", "No active content found",
                "No scripts, program starts, attachments or links were found. This is not a "
                "virus scan.",
            ))
        found_text = ", ".join(
            name for name, count in (
                ("programs", launches), ("scripts", scripts), ("attachments", files),
                ("links", link_count),
            ) if count
        )
        return DocumentSecurityReport(
            isEncrypted=encrypted,
            encryptionAlgorithm=algorithm,
            keyLengthBits=bits,
            permissions=permissions,
            totalSignatures=signatures.totalSignatures,
            signatures=signatures.signatures,
            activeContent=ActiveContentIndicators(
                hasJavascript=scripts > 0, javascriptActionCount=scripts,
                hasLaunchActions=launches > 0, launchActionCount=launches,
                hasEmbeddedFiles=files > 0, embeddedFileCount=files,
                hasExternalUris=link_count > 0, externalUriCount=link_count,
                externalUris=links, hasOpenAction=has_open_action,
            ),
            riskIndicators=risks,
            isSafeVerdict=safe,
            summary=(
                f"{f'Protected with {algorithm}' if encrypted else 'Not protected'}. "
                f"{signatures.totalSignatures} digital signature(s). "
                f"{f'Contains {found_text}' if found_text else 'No active content found'}."
            ),
        )


def _dictionaries(pdf: pikepdf.Pdf) -> list[Any]:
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
