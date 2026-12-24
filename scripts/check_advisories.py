#!/usr/bin/env python3
"""Fails if a Python library of the backend has a known security problem. Needs `pip-audit`."""

import json
import subprocess
import sys
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "backend/requirements.lock"

# Accepted only while no fixed release exists. The reason is decision 3 in docs/phase-15.
NO_FIX_YET = {"CVE-2026-137940"}


def main() -> int:
    answer = subprocess.run(
        [sys.executable, "-m", "pip_audit", "-r", str(LOCK), "--no-deps", "--disable-pip",
         "-f", "json"], capture_output=True, text=True,
    )
    try:
        libraries = json.loads(answer.stdout)["dependencies"]
    except (ValueError, KeyError):
        print(f"The check itself failed:\n{answer.stderr}")
        return 1
    failed = False
    for library in libraries:
        for problem in library.get("vulns", []):
            accepted = NO_FIX_YET & {problem["id"], *problem["aliases"]}
            fixed = problem["fix_versions"]
            failed |= not accepted or bool(fixed)
            print(f"{library['name']} {library['version']}: {problem['id']}, "
                  f"fixed in {', '.join(fixed) or 'no release yet'}"
                  f"{' (accepted)' if accepted and not fixed else ''}")
    print(f"{len(libraries)} libraries checked.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
