"""Starting other programs, such as Tesseract, from a job process."""

import subprocess
import sys
from typing import Any


def _own_memory_limit() -> None:
    """The limit of the job process counts reserved memory, of which Java and browsers
    reserve far more than they use. They get limits of their own."""
    import ctypes
    import resource
    import signal

    if sys.platform == "linux":
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)  # End together with the job process
    _, hard = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS, (hard, hard))


def run_program(command: list[str], timeout: float, **options: Any) -> Any:
    if sys.platform != "win32":
        options["preexec_fn"] = _own_memory_limit
    return subprocess.run(
        command, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout, **options
    )
