"""Advanced PDF Security Inspection & Threat Indicator Engine.

Inspects:
1. Encryption status, algorithm version, key length, and decoded ISO 32000-1 /P permission masks.
2. Digital signatures, certificate validity, ByteRange integrity, and tamper status.
3. Active / executable content indicators: JavaScript (/JS, /JavaScript), Launch actions (/Launch),
   embedded files (/EmbeddedFiles, /EF), and external URIs (/URI) WITHOUT EXECUTING ACTIVE CONTENT.
4. Risk assessment and structured security audit reporting.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from app.engines.pdf_utils import extract_int, extract_objects
from app.engines.security.signatures import PdfSignatureEngine, SignatureVerificationResult

logger = logging.getLogger("startup_pdf.security_inspection")


class SecurityInspectionError(Exception):
    """Raised when security inspection encounters unparseable or fatal document errors."""
    pass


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
    """Production PDF Security, Permissions & Active Content Inspection Engine."""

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
        """Inspect PDF security, permissions, active content, and digital signatures."""
        objects = extract_objects(pdf_bytes)

        # 1. Encryption & Permissions Analysis
        is_encrypted = False
        enc_algo = None
        key_length = None
        # Default full permissions if not encrypted
        p_val = -4

        encrypt_match = re.search(rb"/Encrypt\s+(\d+)\s+0\s+R", pdf_bytes)
        if encrypt_match:
            is_encrypted = True
            enc_id = int(encrypt_match.group(1))
            enc_body = objects.get(enc_id, (0, b""))[1]

            v_val = extract_int(enc_body, "V") or 1
            r_val = extract_int(enc_body, "R") or 2
            p_val = extract_int(enc_body, "P") or -4
            length_val = extract_int(enc_body, "Length") or (40 if v_val == 1 else 128)
            key_length = length_val

            if v_val == 1:
                enc_algo = f"Standard RC4 (40-bit, R{r_val})"
            elif v_val == 2:
                enc_algo = f"Standard RC4 ({length_val}-bit, R{r_val})"
            elif v_val == 4:
                enc_algo = f"Standard AES/RC4 ({length_val}-bit Crypt Filter, R{r_val})"
            elif v_val == 5:
                enc_algo = f"Standard AES-256 (R{r_val})"
            else:
                enc_algo = f"Standard Security Handler (V{v_val}, R{r_val})"

        # Decode 32-bit permissions mask
        permissions = cls.decode_permissions_mask(p_val)

        # 2. Digital Signatures Verification
        sig_result = PdfSignatureEngine.verify_signatures(pdf_bytes)
        signatures = sig_result.signatures

        # 3. Active & Executable Content Discovery (NEVER EXECUTED)
        # Javascript detection
        js_matches = list(re.finditer(rb"/(?:JavaScript|JS)\b", pdf_bytes))
        has_js = len(js_matches) > 0

        # Launch action detection (executable spawning)
        launch_matches = list(re.finditer(rb"/S\s*/Launch\b", pdf_bytes))
        has_launch = len(launch_matches) > 0

        # Embedded files detection
        ef_matches = list(re.finditer(rb"/(?:EmbeddedFiles|EF)\b", pdf_bytes))
        has_ef = len(ef_matches) > 0

        # External URI detection
        uri_matches = list(re.finditer(rb"/URI\s*\(([^)]+)\)", pdf_bytes))
        external_uris: list[str] = []
        for u in uri_matches:
            try:
                uri_str = u.group(1).decode("latin-1")
                if uri_str not in external_uris and len(external_uris) < 20:
                    external_uris.append(uri_str)
            except Exception:
                pass
        has_uri = len(uri_matches) > 0

        # Open action detection
        open_action = bool(re.search(rb"/OpenAction\b", pdf_bytes))

        active_content = ActiveContentIndicators(
            hasJavascript=has_js,
            javascriptActionCount=len(js_matches),
            hasLaunchActions=has_launch,
            launchActionCount=len(launch_matches),
            hasEmbeddedFiles=has_ef,
            embeddedFileCount=len(ef_matches),
            hasExternalUris=has_uri,
            externalUriCount=len(uri_matches),
            externalUris=external_uris,
            hasOpenAction=open_action,
        )

        # 4. Formulate Risk Indicators
        risks: list[SecurityRiskIndicator] = []
        is_safe = True

        if has_launch:
            risks.append(SecurityRiskIndicator(
                severity="high",
                title="Executable Launch Actions Present (/Launch)",
                description=(
                    "Document contains /Launch actions which request opening external programs "
                    "or shell commands. Startup-PDF suppresses automatic execution. "
                    "Review file source before opening in third-party readers."
                ),
            ))
            is_safe = False

        if has_js:
            risks.append(SecurityRiskIndicator(
                severity="medium",
                title="Embedded JavaScript Detected (/JavaScript)",
                description=(
                    f"Document contains {len(js_matches)} JavaScript stream/action references. "
                    "Scripts were inspected structurally but never executed. Client-side "
                    "scripts can execute arbitrary document events in Acrobat."
                ),
            ))
            is_safe = False

        if has_ef:
            risks.append(SecurityRiskIndicator(
                severity="medium",
                title="Embedded File Attachments (/EmbeddedFiles)",
                description=(
                    f"Document bundles {len(ef_matches)} internal file attachments. "
                    "Embedded files can contain binary payloads."
                ),
            ))

        if has_uri:
            risks.append(SecurityRiskIndicator(
                severity="low",
                title="External Hyperlinks (/URI)",
                description=(
                    f"Document contains {len(uri_matches)} external web links. "
                    "Ensure destination links are trustworthy before clicking."
                ),
            ))

        if sig_result.hasTamperedSignatures:
            risks.append(SecurityRiskIndicator(
                severity="high",
                title="Tampered Digital Signature Detected",
                description=(
                    "One or more digital signatures failed cryptographic digest recalculation. "
                    "Document bytes were altered after the signature was applied."
                ),
            ))
            is_safe = False

        if sig_result.hasExpiredCertificates:
            risks.append(SecurityRiskIndicator(
                severity="medium",
                title="Expired Signer Certificate",
                description=(
                    "One or more digital signatures were produced with or "
                    "now hold expired X.509 certificates."
                ),
            ))

        if is_encrypted and not permissions.canModify:
            risks.append(SecurityRiskIndicator(
                severity="info",
                title="Document Editing Restricted by /P Permissions Mask",
                description=(
                    "Owner has configured permissions prohibiting document content modification."
                ),
            ))

        if not risks:
            risks.append(SecurityRiskIndicator(
                severity="info",
                title="No Active Threats or Tampering Discovered",
                description=(
                    "Document contains no embedded scripts, launch actions, or broken signatures."
                ),
            ))

        enc_desc = f"Encrypted ({enc_algo or 'Standard'})" if is_encrypted else "Unencrypted"
        content_desc = (
            "High risk active content detected (/Launch)."
            if has_launch
            else ("JavaScript present." if has_js else "Clean structural profile.")
        )
        summary = (
            f"Security Audit: {enc_desc}. "
            f"{len(signatures)} digital signature(s). "
            f"{content_desc}"
        )

        return DocumentSecurityReport(
            isEncrypted=is_encrypted,
            encryptionAlgorithm=enc_algo,
            keyLengthBits=key_length,
            permissions=permissions,
            totalSignatures=len(signatures),
            signatures=signatures,
            activeContent=active_content,
            riskIndicators=risks,
            isSafeVerdict=is_safe,
            summary=summary,
        )
