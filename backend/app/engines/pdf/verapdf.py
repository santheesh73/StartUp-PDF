"""The veraPDF validator, which decides whether a file really is PDF/A."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.engines.external import run_program
from app.engines.pdf.document import ToolError

TIMEOUT = 120


def command() -> list[str] | None:
    """How to start veraPDF, or None if it is not installed."""
    path = settings.VERAPDF_PATH or shutil.which("verapdf")
    if not path or not Path(path).is_file():
        return None
    if path.endswith(".jar"):
        java = shutil.which("java")
        return [java, "-Xmx768m", "-jar", path] if java else None
    return [path]


def check(path: Path, level: str) -> tuple[bool, list[dict[str, Any]]]:
    """Validate against a level such as "2b". Returns the verdict and the failed rules."""
    start = command()
    if start is None:
        raise ToolError(
            "PDF/A files cannot be checked, because veraPDF is not installed on this server.",
            "PDFA_VALIDATOR_UNAVAILABLE",
        )
    try:
        done = run_program(
            [*start, "-f", level, "--format", "json", "--maxfailuresdisplayed", "1",
             "--nonpdfext", str(path)],
            timeout=TIMEOUT,
        )
        job = json.loads(done.stdout)["report"]["jobs"][0]
        if "validationResult" not in job:
            problem = "The file structure is damaged, so veraPDF cannot read it. Repair it first."
            return False, [
                {"clause": "6.1", "testNumber": 1, "failedChecks": 1, "description": problem}
            ]
        result = job["validationResult"]
        result = result[0] if isinstance(result, list) else result
        details = result["details"]
        return bool(result["compliant"]) and details["failedRules"] == 0, [
            rule for rule in details.get("ruleSummaries", []) if rule["ruleStatus"] == "FAILED"
        ]
    except subprocess.TimeoutExpired as err:
        raise ToolError("Checking the PDF/A file took too long.", "PDFA_CHECK_FAILED") from err
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as err:
        raise ToolError("The file could not be checked.", "PDFA_CHECK_FAILED") from err
