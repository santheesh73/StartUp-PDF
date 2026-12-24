"""Client addresses behind proxies, and download headers."""

import ipaddress
import re
import unicodedata
from urllib.parse import quote

from fastapi import Request

from app.core.config import settings


def client_address(request: Request) -> str:
    """The address of the caller. Forwarded addresses count only if a trusted proxy sent them."""
    peer = request.client.host if request.client else "unknown"
    if not _is_trusted(peer):
        return peer
    forwarded = ",".join(request.headers.getlist("x-forwarded-for"))
    # Each proxy adds the address it saw at the end, so read from the end
    for part in reversed([p.strip() for p in forwarded.split(",") if p.strip()]):
        try:
            address = str(ipaddress.ip_address(part))
        except ValueError:
            return peer
        if not _is_trusted(address):
            return address
        peer = address
    return peer


def _is_trusted(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return any(ip in ipaddress.ip_network(n, strict=False) for n in settings.TRUSTED_PROXIES)


def content_disposition(filename: str) -> str:
    """An attachment header that is safe for every filename (RFC 6266 and RFC 5987)."""
    name = "".join(c for c in filename if unicodedata.category(c) not in ("Cc", "Cs", "Cf")
                   or c in "\u200c\u200d")  # Joiners are needed to spell Indian languages
    name = name.strip() or "document.pdf"
    stem, dot, extension = name.rpartition(".")
    if not dot:
        stem, extension = name, ""
    plain = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode()
    plain = re.sub(r"[^A-Za-z0-9 ._()-]+", "_", plain).strip(" ._") or "document"
    extension = re.sub(r"[^A-Za-z0-9]", "", extension)
    fallback = f"{plain}.{extension}" if extension else plain
    return f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(name, safe='')}"
