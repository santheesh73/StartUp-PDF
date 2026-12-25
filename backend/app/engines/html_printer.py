"""Prints one HTML file to PDF: `python -m app.engines.html_printer in out size orientation`.

It runs in a process of its own. The page cannot run scripts, and every request is answered
here: the first with the file, all others with a refusal. Only `data:` addresses need no
request. As a second barrier the browser is offline and its proxy leads nowhere.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

ADDRESS = "http://document.invalid/"
FLAGS = [
    "--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>",
    "--host-resolver-rules=MAP * ~NOTFOUND", "--disable-background-networking",
    "--disable-webrtc", "--no-pings", "--disable-dev-shm-usage",
]


def main(source: str, target: str, size: str, orientation: str) -> int:
    from playwright.sync_api import ConsoleMessage, Error, Route, sync_playwright

    data = Path(source).read_bytes()
    try:
        data.decode("utf-8")
        kind = "text/html; charset=utf-8"
    except UnicodeDecodeError:
        kind = "text/html"  # The browser reads the encoding from the file
    blocked = 0
    served = False

    def answer(route: Route) -> None:
        nonlocal blocked, served
        request = route.request
        if request.url == ADDRESS and request.is_navigation_request() and not served:
            served = True
            route.fulfill(body=data, content_type=kind)
            return
        blocked += 1
        if request.is_navigation_request():
            route.fulfill(status=204)  # Stay on the page
        else:
            route.abort()

    with sync_playwright() as playwright:
        program = os.environ.get("CHROMIUM_PATH") or playwright.chromium.executable_path
        if not Path(program).is_file():
            return 3

        def start(sandbox: bool):  # type: ignore[no-untyped-def]
            return playwright.chromium.launch(
                executable_path=program, args=FLAGS, chromium_sandbox=sandbox,
                env={**os.environ, "HOME": tempfile.gettempdir()},
            )

        try:
            browser = start(sandbox=os.geteuid() != 0)  # Chromium has no sandbox for root
        except Error:
            browser = start(sandbox=False)  # The container does not allow one
        context = browser.new_context(java_script_enabled=False, service_workers="block")
        context.route("**/*", answer)
        page = context.new_page()

        def refused(message: ConsoleMessage) -> None:
            # The browser refuses file: addresses itself, without a request
            nonlocal blocked
            blocked += "Not allowed to load local resource" in message.text

        page.on("console", refused)
        page.goto(ADDRESS, wait_until="load")
        context.set_offline(True)
        page.pdf(
            path=target, format=size, landscape=orientation == "landscape",
            print_background=True, prefer_css_page_size=True,
            margin=dict.fromkeys(("top", "right", "bottom", "left"), "12mm"),
        )
        browser.close()
    print(json.dumps({"blocked": blocked}))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
