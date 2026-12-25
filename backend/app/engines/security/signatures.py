"""Visible and cryptographic signatures. The cryptography is done by pyHanko."""

import io
import warnings
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from pikepdf import Pdf
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from app.engines.pdf.document import InvalidParameters, ToolError, document_bytes, open_document
from app.engines.pdf.images import decode_image
from app.engines.pdf.overlay import Overlay
from app.engines.pdf.pages import visual_matrix, visual_rect, visual_size
from app.engines.pdf.text import draw_text, fit_size, is_visible

with warnings.catch_warnings():
    warnings.simplefilter("ignore")  # Deprecated key types that pyHanko still imports
    from pyhanko.keys import load_certs_from_pemder_data, load_private_key_from_pemder_data
    from pyhanko.pdf_utils.content import PdfContent
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.pdf_utils.layout import (
        AxisAlignment,
        BoxConstraints,
        Margins,
        SimpleBoxLayoutRule,
    )
    from pyhanko.pdf_utils.misc import PdfError
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign import fields, signers
    from pyhanko.sign.diff_analysis import ModificationLevel
    from pyhanko.sign.general import SigningError
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko.sign.validation.errors import SignatureValidationError
    from pyhanko.stamp import StaticStampStyle
    from pyhanko_certvalidator import ValidationContext
    from pyhanko_certvalidator.registry import SimpleCertificateStore


class SignatureError(ToolError):
    default_code = "SIGNING_FAILED"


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


@dataclass
class DigitalSignatureOptions:
    signerName: str = "Authorized Signer"
    reason: str | None = None
    location: str | None = None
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
    # The signature can be intact although nobody vouches for the name in the certificate
    identityVerified: bool = False
    isSelfSigned: bool = False


@dataclass
class SignatureInspectionResult:
    totalSignatures: int
    signatures: list[SignatureVerificationResult]
    hasValidSignatures: bool
    hasTamperedSignatures: bool
    hasExpiredCertificates: bool


class PdfSignatureEngine:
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
            raise SignatureError("The certificate cannot be read.") from err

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
    def sign_visually(pdf_bytes: bytes, options: VisualSignatureOptions) -> bytes:
        """Draw a signature on a page. This is a picture and proves nothing by itself."""
        with open_document(pdf_bytes) as pdf, Overlay(pdf) as overlay:
            _check_place(pdf, options)
            x, y, width, height = options.x, options.y, options.width, options.height

            def draw(canvas: Canvas, page_width: float, page_height: float) -> None:
                canvas.translate(x, page_height - y - height)
                _draw_signature(canvas, options, width, height)

            overlay.draw(options.pageNumber - 1, draw)
            overlay.apply()
            return document_bytes(pdf)

    @staticmethod
    def sign_digitally(pdf_bytes: bytes, options: DigitalSignatureOptions) -> bytes:
        """Add a cryptographic signature. Existing content and signatures stay untouched."""
        cert_data, key_data = options.certPemOrDer, options.keyPemOrDer
        if bool(cert_data) != bool(key_data):
            raise InvalidParameters("Give both a certificate and its private key, or neither.")
        if not cert_data or not key_data:
            cert_data, key_data = PdfSignatureEngine.generate_test_certificate(
                options.signerName, organization="Self-signed, identity not verified"
            )
        signer = _signer(cert_data, key_data, options.keyPassword)

        with open_document(pdf_bytes) as pdf:
            visual = options.visualSignature
            page, box, style = 0, None, None
            if visual:
                _check_place(pdf, visual)
                page = visual.pageNumber - 1
                helper = pdf.pages[page]
                rect = visual_rect(helper, visual.x, visual.y, visual.width, visual.height)
                box = (round(rect[0]), round(rect[1]), round(rect[2]), round(rect[3]))
                style = _appearance(visual, visual_matrix(helper), box)
        try:
            writer = IncrementalPdfFileWriter(io.BytesIO(pdf_bytes), strict=False)
            taken = {name for name, _, _ in fields.enumerate_sig_fields(writer)}
            number = 1
            while f"Signature{number}" in taken:
                number += 1
            name = f"Signature{number}"
            metadata = signers.PdfSignatureMetadata(
                field_name=name, name=options.signerName, reason=options.reason or None,
                location=options.location or None, contact_info=options.contactInfo or None,
                md_algorithm="sha256",
            )
            output = _apart(lambda: signers.PdfSigner(
                metadata, signer=signer, stamp_style=style,
                new_field_spec=fields.SigFieldSpec(name, on_page=page, box=box),
            ).sign_pdf(writer))
        except (PdfError, SigningError, ValueError, TypeError, NotImplementedError) as err:
            raise SignatureError("The document could not be signed.") from err
        result = bytes(output.getbuffer())
        check = PdfSignatureEngine.verify_signatures(result)
        if not check.signatures or not check.signatures[-1].isValid:
            raise SignatureError("The new signature did not pass its own check.")
        return result

    @staticmethod
    def verify_signatures(pdf_bytes: bytes) -> SignatureInspectionResult:
        """Check whether each signature still fits the document, and who signed."""
        results: list[SignatureVerificationResult] = []
        try:
            reader = PdfFileReader(io.BytesIO(pdf_bytes), strict=False)
            embedded = [] if reader.encrypted else list(reader.embedded_signatures)
        except Exception as err:  # noqa: BLE001 - pyHanko has many error types for bad files
            if b"/ByteRange" not in pdf_bytes:
                embedded = []
            else:
                raise SignatureError("The signatures cannot be read.") from err
        for signature in embedded:
            results.append(_verify(signature, len(pdf_bytes)))
        return SignatureInspectionResult(
            totalSignatures=len(results),
            signatures=results,
            hasValidSignatures=any(r.isValid for r in results),
            hasTamperedSignatures=any(r.isTampered for r in results),
            hasExpiredCertificates=any(r.certExpired for r in results),
        )


def _apart(work: Callable[[], Any]) -> Any:
    """pyHanko starts an event loop of its own, which needs a thread without one."""
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(work).result()


def _check_place(pdf: Pdf, options: VisualSignatureOptions) -> None:
    if not 1 <= options.pageNumber <= len(pdf.pages):
        raise InvalidParameters(f"Page {options.pageNumber} is out of bounds.")
    width, height = visual_size(pdf.pages[options.pageNumber - 1])
    if (
        options.width < 10 or options.height < 8 or options.x < 0 or options.y < 0
        or options.x + options.width > width + 0.5 or options.y + options.height > height + 0.5
    ):
        raise InvalidParameters("The signature does not fit on the page at this place.")


def _draw_signature(
    canvas: Canvas, options: VisualSignatureOptions, width: float, height: float
) -> None:
    if options.imageBytes:
        # Transparent parts stay clear, so that the text under a signature stays readable
        image = ImageReader(decode_image(options.imageBytes, keep_transparency=True)[0])
        canvas.drawImage(image, 0, 0, width, height, mask="auto", preserveAspectRatio=True)
        return
    if options.signatureType == "image":
        raise InvalidParameters("The signature image is missing.")
    name = " ".join(options.signerName.split())
    if not is_visible(name):
        raise InvalidParameters("Enter the name of the signer.")
    size = fit_size(name, min(36, height * 0.55), width - 8)
    canvas.setFillColorRGB(0.07, 0.15, 0.45)
    draw_text(canvas, 4, height * 0.36, name, size, italic=True)
    canvas.setStrokeColorRGB(0.4, 0.4, 0.4)
    canvas.setLineWidth(0.6)
    canvas.line(2, height * 0.2, width - 2, height * 0.2)


def _appearance(
    options: VisualSignatureOptions,
    matrix: tuple[float, ...],
    box: tuple[int, int, int, int],
) -> StaticStampStyle:
    """The picture of a digital signature, turned upright on rotated pages."""
    buffer = io.BytesIO()
    width, height = box[2] - box[0], box[3] - box[1]
    canvas = Canvas(buffer, pagesize=(width, height), invariant=1)
    a, b, c, d = matrix[:4]
    canvas.transform(a, b, c, d, width if a + c < 0 else 0, height if b + d < 0 else 0)
    _draw_signature(canvas, options, options.width, options.height)
    canvas.showPage()
    canvas.save()
    return StaticStampStyle(
        border_width=0,
        background=_Picture(buffer.getvalue(), width, height),
        background_layout=SimpleBoxLayoutRule(
            x_align=AxisAlignment.ALIGN_MID, y_align=AxisAlignment.ALIGN_MID,
            margins=Margins(0, 0, 0, 0),
        ),
    )


class _Picture(PdfContent):
    """The first page of a PDF in memory, used as the picture of a signature field."""

    def __init__(self, data: bytes, width: float, height: float) -> None:
        super().__init__(box=BoxConstraints(width=width, height=height))
        self.data = data

    def render(self) -> bytes:
        writer: Any = self._ensure_writer
        page = writer.import_page_as_xobject(PdfFileReader(io.BytesIO(self.data)))
        self.resources.xobject["/Picture"] = page
        return b"/Picture Do"


def _signer(cert_data: bytes, key_data: bytes, password: str | None) -> signers.SimpleSigner:
    try:
        certificates = list(load_certs_from_pemder_data(cert_data))
        key = load_private_key_from_pemder_data(
            key_data, passphrase=password.encode() if password else None
        )
        public = serialization.load_der_private_key(key.dump(), None).public_key()
    except Exception as err:  # noqa: BLE001 - many error types for unreadable keys
        raise SignatureError(
            "The certificate, the private key or its password is not correct."
        ) from err
    own = next(
        (
            c for c in certificates
            if x509.load_der_x509_certificate(c.dump()).public_key() == public
        ),
        None,
    )
    if own is None:
        raise SignatureError("The private key does not belong to the certificate.")
    if PdfSignatureEngine.parse_certificate_info(own.dump())["isExpired"]:
        raise SignatureError("The certificate is not valid today.")
    store = SimpleCertificateStore()  # type: ignore[no-untyped-call]
    store.register_multiple(certificates)
    return signers.SimpleSigner(signing_cert=own, signing_key=key, cert_registry=store)


def _verify(signature: Any, size: int) -> SignatureVerificationResult:
    sig = signature.sig_object
    error = None
    intact = valid = trusted = changed = False
    certificate = None
    try:
        certificate = x509.load_der_x509_certificate(signature.signer_cert.dump())
        status = _apart(
            lambda: validate_pdf_signature(signature, ValidationContext(allow_fetching=False))
        )
        intact, valid, trusted = status.intact, status.valid, status.trusted
        changed = status.modification_level != ModificationLevel.NONE
        if status.modification_level == ModificationLevel.OTHER or status.docmdp_ok is False:
            intact, error = False, "The document was changed after it was signed."
    except (SignatureValidationError, PdfError, ValueError, TypeError) as err:
        error = "The signature cannot be checked."
        del err
    if not error and not (intact and valid):
        error = "The document was changed after it was signed."
    now = datetime.now(UTC)
    self_signed = bool(certificate and certificate.issuer == certificate.subject)
    if not error and not trusted:
        error = "Identity not verified: the certificate is self-signed." if self_signed else (
            "Identity not verified: the certificate is not from a known issuer."
        )
    names = certificate.subject.get_attributes_for_oid(NameOID.COMMON_NAME) if certificate else []
    timestamp = signature.self_reported_timestamp
    return SignatureVerificationResult(
        signatureId=signature.field_name,
        signerName=str(names[0].value) if names else str(sig.get("/Name", "Unknown")),
        signingTime=timestamp.isoformat() if timestamp else None,
        reason=str(sig["/Reason"]) if "/Reason" in sig else None,
        location=str(sig["/Location"]) if "/Location" in sig else None,
        isValid=intact and valid,
        isTampered=not (intact and valid),
        certExpired=bool(certificate and not (
            certificate.not_valid_before_utc <= now <= certificate.not_valid_after_utc
        )),
        certSubject=certificate.subject.rfc4514_string() if certificate else None,
        certIssuer=certificate.issuer.rfc4514_string() if certificate else None,
        byteRange=[int(v) for v in signature.byte_range],
        totalFileSize=size,
        hasPostSignatureModifications=changed,
        error=error,
        identityVerified=trusted,
        isSelfSigned=self_signed,
    )
