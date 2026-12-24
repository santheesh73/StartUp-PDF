"""Real PDF files used to prove that tools work. Regenerate with `generate.py`."""

from pathlib import Path

FILES = Path(__file__).parent / "files"
PASSWORD = "open-sesame-42"
OWNER_PASSWORD = "owner-secret-42"


def real(name: str) -> Path:
    path = FILES / name
    assert path.is_file(), f"Missing fixture {name}. Run tests/fixtures/real/generate.py"
    return path


def marker(page: int) -> str:
    return f"PAGE{page}-MARKER"


def secret(page: int) -> str:
    return f"SECRET-{page}-ZQXJ"


# Ordinary, unencrypted documents with three pages. Page N holds marker(N) and secret(N).
THREE_PAGE_TEXT = [
    "report.pdf",
    "embedded_font.pdf",
    "libreoffice.pdf",
    "inherited.pdf",
    "object_streams.pdf",
    "links.pdf",
]
ENCRYPTED = ["encrypted_aes256.pdf", "encrypted_aes128.pdf", "encrypted_rc4.pdf"]
