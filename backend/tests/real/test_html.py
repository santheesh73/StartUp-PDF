"""HTML to PDF with a real browser."""

import base64
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pikepdf
import pytest
from playwright.sync_api import sync_playwright

from app.core.config import settings
from app.engines.pdf.document import ToolError
from app.engines.pdf.tools import to_pdf
from tests.fixtures.real.generate import TAMIL
from tests.real.helpers import assert_valid_output, pdfium_text, render, run_tool

PIXEL = (
    "data:image/svg+xml;base64,"
    + base64.b64encode(
        b'<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80">'
        b'<rect width="80" height="80" fill="#00f"/></svg>'
    ).decode()
)


def convert(folder: Path, html: str | bytes, **parameters: Any) -> tuple[Path, dict[str, Any]]:
    source, output = folder / "page.bin", folder / "page.out"
    source.write_bytes(html.encode() if isinstance(html, str) else html)
    result = run_tool("html-to-pdf", source, output, **parameters)
    assert_valid_output(output, result["pageCount"])
    return output, result


def share(path: Path, red: int, green: int, blue: int) -> float:
    return float((abs(render(path).astype(int) - (red, green, blue)).max(axis=2) < 40).mean())


def test_a_page_is_printed_as_it_looks(tmp_path: Path) -> None:
    html = f"""<html><head><style>
        h1 {{ color: red; font-size: 60px }} td {{ border: 1px solid }}
        .box {{ background: #0a0; height: 200px }} @media screen {{ .paper {{ display: none }} }}
        </style></head><body><h1>Title</h1><p>{TAMIL} Ünï</p><div class="box"></div>
        <table><tr><td>Cell</td></tr></table><img src="{PIXEL}">
        <p class="paper">Only on paper</p>
        <p style="page-break-before: always">Second page</p></body></html>"""
    output, result = convert(tmp_path, html)
    assert result["pageCount"] == 2 and result["blockedRequests"] == 0
    assert result["warnings"] == []
    text = pdfium_text(output, 1)
    run_tool("pdf-to-markdown", output, tmp_path / "page.md")
    assert TAMIL in (tmp_path / "page.md").read_text()
    for part in ("Title", "Ünï", "Cell", "Only on paper"):
        assert part in text
    assert "Second page" in pdfium_text(output, 2)
    assert share(output, 0, 170, 0) > 0.1  # The box, 200 pixels high
    assert share(output, 0, 0, 255) > 0.005  # The image
    assert share(output, 255, 0, 0) > 0.001  # The title


@pytest.mark.parametrize(("size", "landscape", "expected"), [
    ("A4", False, (595, 842)), ("Letter", True, (792, 612)),
])
def test_page_size(
    size: str, landscape: bool, expected: tuple[int, int], tmp_path: Path
) -> None:
    output, _ = convert(tmp_path, "<p>x</p>", pageSize=size, landscape=landscape)
    with pikepdf.open(output) as pdf:
        box = [float(v) for v in pdf.pages[0].mediabox]
    assert box[2:] == pytest.approx(expected, abs=1.5)


def test_encoding_named_in_the_file(tmp_path: Path) -> None:
    output, _ = convert(
        tmp_path, '<meta charset="windows-1252"><p>Größe'.encode("cp1252")
    )
    assert "Größe" in pdfium_text(output, 1)


def test_scripts_do_not_run(tmp_path: Path) -> None:
    html = """<p id=a>before</p><script>document.getElementById('a').textContent='changed'
        </script><img src=x onerror="document.body.textContent='changed'">
        <noscript>no script</noscript>"""
    text = pdfium_text(convert(tmp_path, html)[0], 1)
    assert "before" in text and "no script" in text and "changed" not in text


@pytest.fixture(params=["127.0.0.1", "localhost"])
def trap(request: pytest.FixtureRequest) -> Iterator[tuple[str, list[str]]]:
    """A server on this machine that records every connection."""
    seen: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            seen.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"TOPSECRET")

        def log_message(self, *_: Any) -> None:
            pass

    class Server(ThreadingHTTPServer):
        def get_request(self) -> Any:
            seen.append("connection")
            return super().get_request()

    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"{request.param}:{server.server_address[1]}", seen
    server.shutdown()
    server.server_close()


def test_nothing_inside_or_outside_can_be_reached(
    tmp_path: Path, trap: tuple[str, list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Holds even where Linux does not allow the extra empty network."""
    monkeypatch.setattr(to_pdf, "without_network", lambda: ())
    host, seen = trap
    secret = tmp_path / "secret.html"
    secret.write_text("TOPSECRET")
    file, url = secret.as_uri(), f"http://{host}"
    html = f"""<html><head>
        <link rel=stylesheet href="{url}/css"><link rel=preload as=image href="{url}/preload">
        <link rel=prefetch href="{url}/prefetch"><link rel=preconnect href="{url}">
        <link rel=dns-prefetch href="{url}"><link rel=icon href="{url}/icon">
        <style>@import "{url}/import"; @font-face {{ font-family: f; src: url({url}/font) }}
        body {{ font-family: f; background: url({url}/background) }}</style></head><body>
        visible <img src="{url}/image"><img src="{file}"><img srcset="{url}/set 1x">
        <iframe src="{url}/frame"></iframe><iframe src="{file}"></iframe>
        <iframe src="file:///etc/passwd"></iframe><iframe src="view-source:{file}"></iframe>
        <iframe srcdoc="<iframe src='{file}'></iframe><img src='{url}/inner'>"></iframe>
        <object data="{file}"></object><embed src="{url}/embed"><video src="{url}/video"
        poster="{url}/poster"></video><audio src="{url}/audio" autoplay></audio>
        <svg><image href="{url}/svg"/><use href="{url}/use#a"/></svg>
        <img src="http://169.254.169.254/latest/meta-data"><img src="ftp://{host}/x">
        <img src="//{host}/relative"><a href="{url}/link" ping="{url}/ping">link</a>
        </body></html>"""
    output, result = convert(tmp_path, html)
    assert "visible" in pdfium_text(output, 1)
    assert seen == []
    for number in range(1, result["pageCount"] + 1):
        text = pdfium_text(output, number)
        assert "TOPSECRET" not in text and "root:" not in text
    assert result["blockedRequests"] > 10
    assert any("were not loaded" in w for w in result["warnings"])


@pytest.mark.parametrize("target", ["trap", "file"])
@pytest.mark.parametrize("wrapper", [
    '<meta http-equiv=refresh content="0; url={}">visible',
    '<base href="{}"><img src="x">visible',
])
def test_the_page_cannot_lead_elsewhere(
    wrapper: str, target: str, tmp_path: Path, trap: tuple[str, list[str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(to_pdf, "without_network", lambda: ())
    secret = tmp_path / "secret.html"
    secret.write_text("TOPSECRET")
    url = f"http://{trap[0]}/" if target == "trap" else secret.as_uri()
    text = pdfium_text(convert(tmp_path, wrapper.format(url))[0], 1)
    assert "visible" in text and "TOPSECRET" not in text
    assert trap[1] == []


def test_problems_are_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "a"
    source.write_bytes(b"no markup")
    cases: list[tuple[str, dict[str, Any]]] = [
        ("INVALID_HTML", {}), ("INVALID_PARAMETERS", {"pageSize": "A0"})
    ]
    for code, parameters in cases:
        with pytest.raises(ToolError) as error:
            run_tool("html-to-pdf", source, tmp_path / "o", **parameters)
        assert error.value.code == code
    source.write_bytes(b"<p>x")
    monkeypatch.setattr(settings, "CHROMIUM_PATH", "/nonexistent/chromium")
    with pytest.raises(ToolError) as error:
        run_tool("html-to-pdf", source, tmp_path / "o")
    assert error.value.code == "HTML_ENGINE_UNAVAILABLE"
    assert not (tmp_path / "o").exists()


@pytest.mark.skipif(sys.platform != "linux", reason="The folder has another name elsewhere")
def test_browser_in_its_usual_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`playwright install` puts the browser into the home folder. Seen first on GitHub."""
    with sync_playwright() as playwright:
        installed = Path(playwright.chromium.executable_path)
    folder = next(p for p in installed.parents if p.name.startswith("chromium"))
    cache = tmp_path / "home" / ".cache" / "ms-playwright"
    cache.mkdir(parents=True)
    (cache / folder.name).symlink_to(folder)
    monkeypatch.setattr(settings, "CHROMIUM_PATH", "")
    monkeypatch.delenv("PLAYWRIGHT_BROWSERS_PATH", raising=False)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    output, _ = convert(tmp_path, "<p>From the usual folder</p>")
    assert "From the usual folder" in pdfium_text(output, 1)
