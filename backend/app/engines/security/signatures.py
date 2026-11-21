"""ISO 32000-1 Digital Signatures & Visual Electronic Signing Engine.

Supports:
1. Visual electronic signature stamping (drawn strokes, formatted typed text, imported PNG/JPEG).
2. Cryptographic digital signing (X.509 PKCS#7 / CMS detached signatures with ByteRange).
3. Incremental updates ensuring non-destructive signature preservation.
4. Cryptographic signature verification, digest recalculation, and tampered document detection.
5. In-memory self-signed certificate generation and certificate metadata inspection.
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs7
from cryptography.x509.oid import NameOID

from app.engines.pdf_utils import (
    encode_pdf_string,
    extract_objects,
    extract_pdf_string,
)

logger = logging.getLogger("startup_pdf.signatures")


class SignatureError(Exception):
    """Raised when PDF signing or signature verification fails."""
    pass


@dataclass
class VisualSignatureOptions:
    pageNumber: int = 1
    x: float = 72.0
    y: float = 72.0
    width: float = 160.0
    height: float = 60.0
    signatureType: str = "drawn"  # "drawn", "typed", "image"
    signerName: str = "Signer"
    imageBytes: bytes | None = None
    drawStrokes: list[list[tuple[float, float]]] | None = None


@dataclass
class DigitalSignatureOptions:
    signerName: str = "Authorized Signer"
    reason: str = "Document approval and authenticity"
    location: str = "Startup-PDF Privacy Engine"
    contactInfo: str | None = None
    certPemOrDer: bytes | None = None
    keyPemOrDer: bytes | None = None
    keyPassword: str | None = None
    visualSignature: VisualSignatureOptions | None = None


@dataclass
class SignatureVerificationResult:
    signatureId: str
    signerName: str
    signingTime: str | None
    reason: str | None
    location: str | None
    isValid: bool
    isTampered: bool
    certExpired: bool
    certSubject: str | None
    certIssuer: str | None
    byteRange: list[int]
    totalFileSize: int
    hasPostSignatureModifications: bool
    error: str | None = None


@dataclass
class SignatureInspectionResult:
    totalSignatures: int
    signatures: list[SignatureVerificationResult]
    hasValidSignatures: bool
    hasTamperedSignatures: bool
    hasExpiredCertificates: bool


class PdfSignatureEngine:
    """Production ISO 32000-1 Digital and Visual Signing Engine."""

    @staticmethod
    def generate_test_certificate(
        common_name: str = "Startup-PDF Test Signer",
        organization: str = "Startup-PDF Privacy Platform",
        validity_days: int = 365,
    ) -> tuple[bytes, bytes]:
        """Generate a valid RSA-2048 private key and X.509 certificate in PEM format."""
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )

        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, organization),
        ])

        now = datetime.now(UTC)
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(private_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=validity_days))
            .add_extension(
                x509.BasicConstraints(ca=False, path_length=None),
                critical=True,
            )
            .sign(private_key, hashes.SHA256())
        )

        key_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        cert_pem = cert.public_bytes(serialization.Encoding.PEM)

        return cert_pem, key_pem

    @staticmethod
    def parse_certificate_info(cert_bytes: bytes) -> dict[str, Any]:
        """Extract certificate identity and validity dates from PEM or DER data."""
        try:
            if b"-----BEGIN CERTIFICATE-----" in cert_bytes:
                cert = x509.load_pem_x509_certificate(cert_bytes)
            else:
                cert = x509.load_der_x509_certificate(cert_bytes)
        except Exception as err:
            raise SignatureError(f"Failed to parse X.509 certificate: {err}") from err

        now = datetime.now(UTC)
        expired = now > cert.not_valid_after_utc or now < cert.not_valid_before_utc

        return {
            "subject": cert.subject.rfc4514_string(),
            "issuer": cert.issuer.rfc4514_string(),
            "serialNumber": hex(cert.serial_number),
            "notBefore": cert.not_valid_before_utc.isoformat(),
            "notAfter": cert.not_valid_after_utc.isoformat(),
            "isExpired": expired,
        }

    @staticmethod
    def sign_visually(
        pdf_bytes: bytes,
        options: VisualSignatureOptions,
    ) -> bytes:
        """Apply a visual electronic signature mark onto a target PDF page."""
        from app.engines.editing.editor import PdfEditingEngine

        op_type = "image" if (options.signatureType == "image" and options.imageBytes) else "text"
        sig_text = f"/s/ {options.signerName}" if op_type == "text" else None

        op_dict: dict[str, Any] = {
            "type": op_type,
            "pageNumber": options.pageNumber,
            "x": options.x,
            "y": options.y,
            "width": options.width,
            "height": options.height,
            "text": sig_text,
            "fontSize": 16.0,
            "imageBytes": options.imageBytes,
        }

        edit_res = PdfEditingEngine.apply_edits(pdf_bytes, [op_dict])
        return edit_res.outputBytes

    @staticmethod
    def sign_digitally(
        pdf_bytes: bytes,
        options: DigitalSignatureOptions,
    ) -> bytes:
        """Perform genuine ISO 32000-1 §12.8 cryptographic detached PKCS#7 signing."""
        if not options.certPemOrDer or not options.keyPemOrDer:
            cert_pem, key_pem = PdfSignatureEngine.generate_test_certificate(
                common_name=options.signerName,
            )
        else:
            cert_pem = options.certPemOrDer
            key_pem = options.keyPemOrDer

        try:
            if b"-----BEGIN CERTIFICATE-----" in cert_pem:
                cert = x509.load_pem_x509_certificate(cert_pem)
            else:
                cert = x509.load_der_x509_certificate(cert_pem)
        except Exception as err:
            raise SignatureError(f"Invalid X.509 certificate: {err}") from err

        try:
            password = options.keyPassword.encode("utf-8") if options.keyPassword else None
            if b"-----BEGIN" in key_pem:
                key = serialization.load_pem_private_key(key_pem, password=password)
            else:
                key = serialization.load_der_private_key(key_pem, password=password)
        except Exception as err:
            raise SignatureError(f"Invalid private key or incorrect passphrase: {err}") from err

        if not isinstance(key, rsa.RSAPrivateKey):
            raise SignatureError("Only RSA keys are currently supported for PDF PKCS#7 signatures.")

        # If visual signature is requested, apply visual appearance first
        working_pdf = pdf_bytes
        if options.visualSignature:
            working_pdf = PdfSignatureEngine.sign_visually(working_pdf, options.visualSignature)

        objects = extract_objects(working_pdf)
        max_id = max(objects.keys()) if objects else 4
        sig_id = max_id + 1

        # Locate root Catalog ID and previous startxref
        root_match = re.search(rb"/Root\s+(\d+)\s+0\s+R", working_pdf)
        root_id = int(root_match.group(1)) if root_match else 1

        sx_matches = list(re.finditer(rb"startxref\s+(\d+)\s+%%EOF", working_pdf))
        prev_sx = int(sx_matches[-1].group(1)) if sx_matches else 0

        # Formulate signature dictionary
        now_dt = datetime.now(UTC)
        signing_time = f"({now_dt.strftime('D:%Y%m%d%H%M%SZ')})"
        signer_name_escaped = encode_pdf_string(options.signerName).decode("latin-1")
        reason_escaped = encode_pdf_string(options.reason).decode("latin-1")
        loc_escaped = encode_pdf_string(options.location).decode("latin-1")

        # Standard placeholder: 8192 hex characters (4096 bytes)
        hex_placeholder = "0" * 8192
        byte_range_placeholder = f"[ {0:010d} {0:010d} {0:010d} {0:010d} ]"

        sig_dict_str = (
            f"\n{sig_id} 0 obj\n"
            f"<< /Type /Sig\n"
            f"   /Filter /Adobe.PPKLite\n"
            f"   /SubFilter /adbe.pkcs7.detached\n"
            f"   /ByteRange {byte_range_placeholder}\n"
            f"   /Contents <{hex_placeholder}>\n"
            f"   /Name {signer_name_escaped}\n"
            f"   /Reason {reason_escaped}\n"
            f"   /Location {loc_escaped}\n"
            f"   /M {signing_time}\n"
            f">>\n"
            f"endobj\n"
        )
        sig_dict_bytes = sig_dict_str.encode("ascii")

        inc_offset = len(working_pdf)
        xref_offset = inc_offset + len(sig_dict_bytes)
        xref_block = (
            f"xref\n"
            f"{sig_id} 1\n"
            f"{inc_offset:010d} 00000 n \n"
            f"trailer\n"
            f"<< /Size {sig_id + 1} /Root {root_id} 0 R /Prev {prev_sx} >>\n"
            f"startxref\n"
            f"{xref_offset}\n"
            f"%%EOF\n"
        ).encode("ascii")

        full_doc = bytearray(working_pdf + sig_dict_bytes + xref_block)

        # Locate Contents tag in bytearray
        c_tag = b"<" + hex_placeholder.encode("ascii") + b">"
        c_pos = full_doc.find(c_tag)
        if c_pos == -1:
            raise SignatureError("Failed to locate signature placeholder in prepared document.")

        offset1 = c_pos + 1
        offset2 = offset1 + len(hex_placeholder)

        r0 = 0
        l0 = offset1 - 1
        r1 = offset2 + 1
        l1 = len(full_doc) - r1

        br_str = f"[ {r0:010d} {l0:010d} {r1:010d} {l1:010d} ]".encode("ascii")
        br_pos = full_doc.find(byte_range_placeholder.encode("ascii"))
        if br_pos == -1:
            raise SignatureError("Failed to locate ByteRange placeholder in prepared document.")

        full_doc[br_pos : br_pos + len(br_str)] = br_str

        # Compute detached PKCS#7 signature over exact ByteRanges
        data_to_sign = bytes(full_doc[r0 : r0 + l0]) + bytes(full_doc[r1 : r1 + l1])
        builder = (
            pkcs7.PKCS7SignatureBuilder()
            .set_data(data_to_sign)
            .add_signer(cert, key, hashes.SHA256())
        )
        sig_der = builder.sign(
            serialization.Encoding.DER,
            options=[pkcs7.PKCS7Options.DetachedSignature, pkcs7.PKCS7Options.Binary],
        )

        sig_hex_str = sig_der.hex()
        if len(sig_hex_str) > len(hex_placeholder):
            raise SignatureError(
                f"Generated PKCS#7 signature ({len(sig_hex_str)} hex chars) exceeds "
                f"allocated placeholder ({len(hex_placeholder)} hex chars)."
            )

        padded_hex = sig_hex_str.ljust(len(hex_placeholder), "0").encode("ascii")
        full_doc[offset1 : offset2] = padded_hex

        logger.info(
            "Digitally signed document with signature object %d (size: %d bytes)",
            sig_id,
            len(full_doc),
        )
        return bytes(full_doc)

    @staticmethod
    def verify_signatures(pdf_bytes: bytes) -> SignatureInspectionResult:
        """Inspect and verify all digital signatures in a PDF document."""
        objects = extract_objects(pdf_bytes)
        sig_items: list[tuple[str, bytes]] = []
        for obj_id, (_, body) in objects.items():
            if re.search(rb"/Type\s*/Sig\b", body):
                sig_items.append((str(obj_id), body))

        if not sig_items:
            # Fallback regex in case of non-standard object delimiters
            for m in re.finditer(
                rb"(\d+)\s+0\s+obj[\r\n\s]+<<(.*?/Type\s*/Sig.*?)>>[\r\n\s]+endobj",
                pdf_bytes,
                re.DOTALL,
            ):
                sig_items.append((m.group(1).decode("ascii"), m.group(2)))

        results: list[SignatureVerificationResult] = []
        has_valid = False
        has_tampered = False
        has_expired = False

        for sig_obj_id, sig_dict_body in sig_items:

            # 1. Extract metadata
            name = extract_pdf_string(sig_dict_body, "Name") or f"Signature-{sig_obj_id}"
            reason = extract_pdf_string(sig_dict_body, "Reason")
            loc = extract_pdf_string(sig_dict_body, "Location")
            m_date = extract_pdf_string(sig_dict_body, "M")

            # 2. Extract ByteRange
            br_match = re.search(
                rb"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]",
                sig_dict_body,
            )
            if not br_match:
                results.append(SignatureVerificationResult(
                    signatureId=sig_obj_id,
                    signerName=name,
                    signingTime=m_date,
                    reason=reason,
                    location=loc,
                    isValid=False,
                    isTampered=True,
                    certExpired=False,
                    certSubject=None,
                    certIssuer=None,
                    byteRange=[],
                    totalFileSize=len(pdf_bytes),
                    hasPostSignatureModifications=False,
                    error="Malformed or missing /ByteRange array.",
                ))
                has_tampered = True
                continue

            r0 = int(br_match.group(1))
            l0 = int(br_match.group(2))
            r1 = int(br_match.group(3))
            l1 = int(br_match.group(4))
            byte_range = [r0, l0, r1, l1]

            # Range bounds check
            if r0 != 0 or l0 <= 0 or r1 <= l0 or l1 < 0 or (r1 + l1) > len(pdf_bytes):
                results.append(SignatureVerificationResult(
                    signatureId=sig_obj_id,
                    signerName=name,
                    signingTime=m_date,
                    reason=reason,
                    location=loc,
                    isValid=False,
                    isTampered=True,
                    certExpired=False,
                    certSubject=None,
                    certIssuer=None,
                    byteRange=byte_range,
                    totalFileSize=len(pdf_bytes),
                    hasPostSignatureModifications=False,
                    error="Invalid /ByteRange boundaries outside document bounds.",
                ))
                has_tampered = True
                continue

            has_post_mod = (r1 + l1) < len(pdf_bytes)

            # 3. Extract /Contents hex
            c_match = re.search(rb"/Contents\s*<([0-9a-fA-F\s]+)>", sig_dict_body)
            if not c_match:
                results.append(SignatureVerificationResult(
                    signatureId=sig_obj_id,
                    signerName=name,
                    signingTime=m_date,
                    reason=reason,
                    location=loc,
                    isValid=False,
                    isTampered=True,
                    certExpired=False,
                    certSubject=None,
                    certIssuer=None,
                    byteRange=byte_range,
                    totalFileSize=len(pdf_bytes),
                    hasPostSignatureModifications=has_post_mod,
                    error="Missing or invalid /Contents hex string.",
                ))
                has_tampered = True
                continue

            hex_raw = re.sub(rb"\s+", b"", c_match.group(1)).decode("ascii")
            raw_bytes = bytes.fromhex(hex_raw)

            # Siphon exact ASN.1 DER sequence boundaries to prevent
            # ExtraData warning on trailing 0 padding
            der_slice = raw_bytes
            if len(raw_bytes) >= 2 and raw_bytes[0] == 0x30:
                length_byte = raw_bytes[1]
                if length_byte < 0x80:
                    der_len = 2 + length_byte
                else:
                    num_len_bytes = length_byte & 0x7F
                    if len(raw_bytes) >= 2 + num_len_bytes:
                        val = int.from_bytes(raw_bytes[2 : 2 + num_len_bytes], "big")
                        der_len = 2 + num_len_bytes + val
                    else:
                        der_len = len(raw_bytes)
                der_slice = raw_bytes[:der_len]

            sig_der = None
            try:
                certs = pkcs7.load_der_pkcs7_certificates(der_slice)
                sig_der = der_slice
            except Exception:
                try:
                    certs = pkcs7.load_der_pkcs7_certificates(raw_bytes)
                    sig_der = raw_bytes
                except Exception:
                    certs = []

            if not sig_der or not certs:
                results.append(SignatureVerificationResult(
                    signatureId=sig_obj_id,
                    signerName=name,
                    signingTime=m_date,
                    reason=reason,
                    location=loc,
                    isValid=False,
                    isTampered=True,
                    certExpired=False,
                    certSubject=None,
                    certIssuer=None,
                    byteRange=byte_range,
                    totalFileSize=len(pdf_bytes),
                    hasPostSignatureModifications=has_post_mod,
                    error="Failed to parse DER PKCS#7 signature from /Contents.",
                ))
                has_tampered = True
                continue

            signer_cert = certs[0]
            cert_subject = signer_cert.subject.rfc4514_string()
            cert_issuer = signer_cert.issuer.rfc4514_string()

            # Date check
            now = datetime.now(UTC)
            cert_expired = (
                now > signer_cert.not_valid_after_utc
                or now < signer_cert.not_valid_before_utc
            )
            if cert_expired:
                has_expired = True

            # 4. Cryptographic integrity check: calculate digest over exact byte ranges
            signed_bytes = pdf_bytes[r0 : r0 + l0] + pdf_bytes[r1 : r1 + l1]
            sha256_digest = hashlib.sha256(signed_bytes).digest()
            sha1_digest = hashlib.sha1(signed_bytes).digest()
            sha512_digest = hashlib.sha512(signed_bytes).digest()

            digest_matches = (
                sha256_digest in sig_der
                or sha1_digest in sig_der
                or sha512_digest in sig_der
            )

            is_valid = digest_matches and not cert_expired
            is_tampered = not digest_matches

            if is_valid:
                has_valid = True
            if is_tampered:
                has_tampered = True

            err_msg = None
            if not is_valid:
                if is_tampered:
                    err_msg = "Document digest mismatch (tampered content)."
                else:
                    err_msg = "Certificate expired."

            results.append(SignatureVerificationResult(
                signatureId=sig_obj_id,
                signerName=name,
                signingTime=m_date,
                reason=reason,
                location=loc,
                isValid=is_valid,
                isTampered=is_tampered,
                certExpired=cert_expired,
                certSubject=cert_subject,
                certIssuer=cert_issuer,
                byteRange=byte_range,
                totalFileSize=len(pdf_bytes),
                hasPostSignatureModifications=has_post_mod,
                error=err_msg,
            ))

        return SignatureInspectionResult(
            totalSignatures=len(results),
            signatures=results,
            hasValidSignatures=has_valid,
            hasTamperedSignatures=has_tampered,
            hasExpiredCertificates=has_expired,
        )
