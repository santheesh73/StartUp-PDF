"""PDF Stream Decompression and Structured Text Extraction Utilities.

Provides robust pure-Python extraction of text strings, font size hints,
and tabular structures from ISO 32000-1 PDF documents.

Handles:
- Decompression of /Filter /FlateDecode streams via zlib
- Extraction of literal strings: (text) Tj
- Extraction of text arrays with kerning offsets: [(text1) -10 (text2)] TJ
- Extraction of hexadecimal strings: <hex> Tj and [<hex1> -10 <hex2>] TJ
- Unescaping of PDF literal string escape sequences (\\(, \\), \\\\, \\n, \\r, \\t)
- Unicode/smart typography normalization for Standard 14 Type 1 PDF fonts
"""

import re
import zlib

# Normalization table for smart punctuation and Unicode symbols
# mapping to Latin-1 / ASCII equivalents for standard PDF Type 1 fonts
TYPOGRAPHY_MAP = {
    "\u2018": "'",   # left single quote
    "\u2019": "'",   # right single quote
    "\u201c": '"',   # left double quote
    "\u201d": '"',   # right double quote
    "\u2014": "--",  # em dash
    "\u2013": "-",   # en dash
    "\u2026": "...", # ellipsis
    "\u2022": "*",   # bullet
    "\u00a0": " ",   # non-breaking space
    "\u200b": "",    # zero-width space
}


def normalize_typography(text: str) -> str:
    """Replace smart quotes and Unicode typography with ASCII/Latin-1 equivalents."""
    for orig, repl in TYPOGRAPHY_MAP.items():
        if orig in text:
            text = text.replace(orig, repl)
    return text


def escape_pdf_literal(text: str) -> str:
    """Normalize typography and escape parenthesis/backslashes for PDF string literals."""
    norm = normalize_typography(text)
    # Strip carriage returns and replace raw newlines with spaces in single-line Tj
    clean = norm.replace("\r", " ").replace("\n", " ")
    return clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def decompress_flate_stream(stream_bytes: bytes) -> bytes:
    """Attempt zlib decompression on stream bytes; fallback to raw bytes on failure."""
    try:
        return zlib.decompress(stream_bytes)
    except Exception:
        # Some streams may have leading/trailing whitespace
        try:
            return zlib.decompress(stream_bytes.strip())
        except Exception:
            return stream_bytes


def unescape_pdf_string(raw_str: str) -> str:
    """Unescape PDF literal string escape sequences."""
    s = raw_str.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
    s = s.replace(r"\n", "\n").replace(r"\r", "\r").replace(r"\t", "\t")
    return s


def parse_text_from_stream(stream_data: bytes) -> list[tuple[str, int]]:
    """Extract text lines and approximate font sizes from decompressed PDF content stream."""
    decompressed = decompress_flate_stream(stream_data)
    results: list[tuple[str, int]] = []
    current_font_size = 10

    # Pattern for font sizing: /F1 14 Tf or /Helvetica-Bold 18 Tf
    font_pattern = re.compile(rb"/(?:[A-Za-z0-9_-]+)\s+(\d+(?:\.\d+)?)\s+Tf")
    # Pattern for (text) Tj
    tj_pattern = re.compile(rb"\((.*?)\)\s*Tj")
    # Pattern for [(text) 20 (text2)] TJ
    tj_array_pattern = re.compile(rb"\[(.*?)\]\s*TJ")
    # Pattern for hex strings <48656c6c6f> Tj
    hex_pattern = re.compile(rb"<([0-9a-fA-F]+)>\s*Tj")

    for line in decompressed.splitlines():
        # Check font size updates
        fm = font_pattern.search(line)
        if fm:
            try:
                current_font_size = int(float(fm.group(1)))
            except ValueError:
                pass

        # 1. Match (text) Tj
        for m in tj_pattern.finditer(line):
            try:
                raw_txt = m.group(1).decode("latin-1", errors="replace")
                clean = unescape_pdf_string(raw_txt).strip()
                if clean:
                    results.append((clean, current_font_size))
            except Exception:
                pass

        # 2. Match [(text) 20 (text2)] TJ
        for m in tj_array_pattern.finditer(line):
            array_body = m.group(1)
            # Find all literal strings inside array
            sub_strs: list[str] = []
            for sub_m in re.finditer(rb"\((.*?)\)", array_body):
                try:
                    raw_sub = sub_m.group(1).decode("latin-1", errors="replace")
                    clean_sub = unescape_pdf_string(raw_sub)
                    if clean_sub:
                        sub_strs.append(clean_sub)
                except Exception:
                    pass
            # Also find any hex strings inside array
            for hex_sub in re.finditer(rb"<([0-9a-fA-F]+)>", array_body):
                try:
                    raw_hex = bytes.fromhex(hex_sub.group(1).decode("ascii"))
                    clean_hex = raw_hex.decode("latin-1", errors="replace")
                    if clean_hex:
                        sub_strs.append(clean_hex)
                except Exception:
                    pass

            if sub_strs:
                combined = "".join(sub_strs).strip()
                if combined:
                    results.append((combined, current_font_size))

        # 3. Match <hex> Tj
        for m in hex_pattern.finditer(line):
            try:
                raw_hex = bytes.fromhex(m.group(1).decode("ascii"))
                clean_hex = raw_hex.decode("latin-1", errors="replace").strip()
                if clean_hex:
                    results.append((clean_hex, current_font_size))
            except Exception:
                pass

    return results


def extract_all_text_from_pdf(raw_pdf: bytes) -> list[str]:
    """Extract all text lines from a PDF, searching decompressed streams and raw fallback."""
    # Find all streams
    stream_matches = re.findall(rb"stream[\r\n]+(.*?)[\r\n]+endstream", raw_pdf, re.DOTALL)
    extracted: list[str] = []

    for s_bytes in stream_matches:
        line_items = parse_text_from_stream(s_bytes)
        for text, _ in line_items:
            if text and text not in extracted:
                extracted.append(text)

    # Fallback to direct raw matches if streams yielded nothing
    if not extracted:
        # Raw literal text
        for m in re.finditer(rb"\((.*?)\)\s*Tj", raw_pdf):
            try:
                dec = m.group(1).decode("latin-1", errors="replace")
                clean = unescape_pdf_string(dec).strip()
                if clean and clean not in extracted:
                    extracted.append(clean)
            except Exception:
                pass
        # Raw hex text
        for m in re.finditer(rb"<([0-9a-fA-F]+)>\s*Tj", raw_pdf):
            try:
                raw_h = bytes.fromhex(m.group(1).decode("ascii"))
                dec_h = raw_h.decode("latin-1", errors="replace").strip()
                if dec_h and dec_h not in extracted:
                    extracted.append(dec_h)
            except Exception:
                pass

    return extracted
