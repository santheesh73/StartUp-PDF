#!/usr/bin/env python3
"""Runs the same checks as the CI, on this computer.

    python scripts/check.py                 everything that can run here
    python scripts/check.py backend matrix  only these parts

Use the Python environment of the backend. Parts whose program is missing are reported as
NOT RUN, and the command then fails, because nothing is proven about them. Add
--allow-missing if you accept that. Output goes to the folder check-results/.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "check-results"
BACKEND, WEBSITE, MOBILE = ROOT / "backend", ROOT / "website", ROOT / "mobile"
PYTHON = [sys.executable]
PYTEST = [*PYTHON, "-m", "pytest", "-p", "no:cacheprovider", "-n", "4"]
API = {"NEXT_PUBLIC_API_BASE_URL": "http://localhost:8000/api/v1", "PYTHON": sys.executable}
# Only for this check. It never leaves this computer.
COMPOSE = {
    "AUTH_SECRET_KEY": "check-only-0123456789-abcdefghijkl", "SITE_ORIGIN": "http://localhost:3000",
    "JOB_SECRETS_KEY": "check-only-9876543210-zyxwvutsrqpo",
    "PUBLIC_API_URL": "http://localhost:8000/api/v1",
}

Step = tuple[list[str], Path, dict[str, str]]


def part(folder: Path, *commands: list[str], env: dict[str, str] | None = None) -> list[Step]:
    return [(command, folder, env or {}) for command in commands]


COMPOSE_COMMAND = ["docker", "compose", "-f", "docker-compose.prod.yml", "-p", "startup-pdf-check"]
PARTS: dict[str, list[Step]] = {
    "contracts": part(ROOT, [*PYTHON, "scripts/validate_catalog.py"]),
    "secrets": part(ROOT, [*PYTHON, "scripts/check_secrets.py"]),
    "licences": part(ROOT, [*PYTHON, "scripts/check_licences.py"]),
    "audit": [
        *part(BACKEND, [*PYTHON, "../scripts/check_advisories.py"]),
        *part(WEBSITE, ["npm", "audit", "--omit=dev", "--audit-level=high"]),
    ],
    "backend": part(
        BACKEND, [*PYTHON, "-m", "ruff", "check", "."], [*PYTHON, "-m", "mypy", "app"], PYTEST,
    ),
    "matrix": part(
        ROOT, [*PYTHON, "scripts/real_file_matrix.py", "--images", str(RESULTS / "matrix")]
    ),
    "website": part(
        WEBSITE, ["npm", "run", "typecheck"], ["npm", "run", "lint"], ["npm", "test"],
        ["npm", "run", "build"], env=API,
    ),
    "browser": part(WEBSITE, ["npm", "run", "test:e2e", "--", "--trace", "off"], env=API),
    "mobile": part(
        MOBILE, ["dart", "format", "--output=none", "--set-exit-if-changed", "lib", "test"],
        ["flutter", "analyze"], ["flutter", "test"],
    ),
    "android": part(
        MOBILE, ["flutter", "build", "apk", "--release"], ["flutter", "build", "appbundle"],
    ),
    "docker": part(
        ROOT, [*COMPOSE_COMMAND, "build"], [*COMPOSE_COMMAND, "up", "-d"],
        [*PYTHON, "scripts/check.py", "--wait-until-ready"], env=COMPOSE,
    ),
}
# These use the result of another part, or the same ports or folders
AFTER = {"browser": "website", "docker": "browser", "android": "mobile", "matrix": "backend"}


def missing(name: str) -> str:
    """Why a part cannot run here."""
    for command, _, _ in PARTS[name]:
        if not shutil.which(command[0]):
            return f"{command[0]} is not installed"
    if name == "docker" and subprocess.run(["docker", "info"], capture_output=True).returncode:
        return "the Docker service is not running"
    if name == "android" and not (os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT")):
        return "ANDROID_HOME does not name an Android SDK"
    if name in ("website", "browser", "audit") and not (WEBSITE / "node_modules").exists():
        return "run `npm ci` in website/ first"
    return ""


def run(name: str) -> bool:
    started = time.monotonic()
    ok = True
    with open(RESULTS / f"{name}.log", "w", encoding="utf-8") as log:
        for command, folder, env in PARTS[name]:
            print(f"\n$ {' '.join(command)}", file=log, flush=True)
            if subprocess.run(
                command, cwd=folder, env={**os.environ, **env}, stdout=log, stderr=log
            ).returncode:
                ok = False
                break
        if name == "docker":  # Stop only what this check has started
            subprocess.run([*COMPOSE_COMMAND, "down", "-v"], cwd=ROOT,
                           env={**os.environ, **COMPOSE}, stdout=log, stderr=log)
    print(f"{'passed' if ok else 'FAILED':8} {name} ({time.monotonic() - started:.0f} s)"
          + ("" if ok else f", see check-results/{name}.log"), flush=True)
    if not ok:  # The log can be very long, so name the failed tests here
        text = (RESULTS / f"{name}.log").read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if line.startswith(("FAILED ", "ERROR ")):
                print(f"         {line[:300]}", flush=True)
    return ok


def wait_until_ready() -> int:
    """The website and the API answer, and a worker is running."""
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://localhost:8000/api/v1/health/ready") as answer:
                ready = json.load(answer)
            with urllib.request.urlopen("http://localhost:3000") as page:
                print(ready, page.status)
            return 0
        except OSError as err:
            print(err)
            time.sleep(2)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("parts", nargs="*", metavar="part", help=", ".join(PARTS))
    parser.add_argument("--allow-missing", action="store_true")
    parser.add_argument("--wait-until-ready", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.wait_until_ready:
        return wait_until_ready()
    if unknown := set(options.parts) - set(PARTS):
        parser.error(f"there is no part {', '.join(sorted(unknown))}")
    RESULTS.mkdir(exist_ok=True)
    chosen = [name for name in PARTS if not options.parts or name in options.parts]
    not_run = {name: why for name in chosen if (why := missing(name))}
    waiting = [name for name in chosen if name not in not_run]
    results: dict[str, bool] = {}

    def run_chain(first: str) -> None:
        name: str | None = first
        while name:
            results[name] = run(name)
            name = next((n for n in waiting if AFTER.get(n) == name), None)

    starts = [name for name in waiting if AFTER.get(name) not in waiting]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(run_chain, starts))
    for name, why in not_run.items():
        print(f"NOT RUN  {name}: {why}")
    failed = [name for name, ok in results.items() if not ok]
    return 1 if failed or (not_run and not options.allow_missing) else 0


if __name__ == "__main__":
    sys.exit(main())
