"""Runs PDF work in a separate process with a time and a memory limit.

A damaged or hostile file can then neither freeze nor crash the server.
"""

import logging
import multiprocessing
import os
import shutil
import signal
import sys
import tempfile
import time
import warnings
from collections.abc import Callable
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.engines.pdf.document import ToolError

logger = logging.getLogger("startup_pdf")


class Cancelled(Exception):
    """The caller asked to stop."""


def run_isolated(
    work: Callable[..., Any],
    *arguments: Any,
    timeout: float | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Any:
    """Call `work` in a new process and return its result.

    Raises the ToolError of the work, or one that says that a limit was reached.
    """
    limit = timeout or settings.PROCESSING_TIMEOUT_SECONDS
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    folder = tempfile.mkdtemp(prefix="startup-pdf-")
    child = context.Process(
        target=_child,
        args=(sender, folder, settings.JOB_MEMORY_LIMIT_MB, work, arguments),
        daemon=False,
    )
    try:
        child.start()
        sender.close()
        end = time.monotonic() + limit
        while not receiver.poll(0.1):
            if cancelled():
                raise Cancelled
            if time.monotonic() > end:
                raise ToolError(
                    f"Processing took longer than {limit:g} seconds and was stopped.",
                    "PROCESSING_TIMEOUT", {"timeoutSeconds": limit}, retryable=True,
                )
        try:
            succeeded, value = receiver.recv()
        except (EOFError, OSError):
            raise ToolError(
                "Processing stopped unexpectedly. The file may be damaged.", "PROCESSING_CRASHED"
            ) from None
        if succeeded:
            return value
        raise value
    finally:
        receiver.close()
        _stop(child)
        shutil.rmtree(folder, ignore_errors=True)


def _stop(child: Any) -> None:
    """Stop the process and every program that it started."""
    if child.pid is None:
        return
    if sys.platform == "win32":
        child.kill()
    else:
        child.join(0.5)  # It has sent its result and is about to end
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            if child.is_alive():  # It has not made its own group yet
                child.kill()
    child.join()
    child.close()


def end_with_parent() -> None:
    """Ask Linux to stop this process if the one that started it is killed."""
    if sys.platform == "linux":
        import ctypes

        ctypes.CDLL(None).prctl(1, signal.SIGKILL)  # PR_SET_PDEATHSIG


def _child(
    sender: Connection, folder: str, memory: int, work: Callable[..., Any], arguments: tuple[Any]
) -> None:
    if sys.platform != "win32":
        import resource

        os.setsid()
        end_with_parent()
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        resource.setrlimit(resource.RLIMIT_AS, (memory * 1024 * 1024, hard))
    warnings.simplefilter("ignore")  # Some libraries put document contents in warnings
    os.environ["TMPDIR"] = tempfile.tempdir = folder
    try:
        reply = (True, work(*arguments))
    except ToolError as err:
        reply = (False, err)
    except MemoryError:
        reply = (False, ToolError("The file needs too much memory.", "OUT_OF_MEMORY"))
    except Exception as err:  # noqa: BLE001 - the server must hear of every failure
        # The message could contain text of the document
        logger.error("Processing failed with %s", type(err).__name__)
        reply = (False, ToolError(
            "The file could not be processed.", details={"errorType": type(err).__name__}
        ))
    sender.send(reply)
    sender.close()


def run_tool(
    tool_id: str, inputs: list[Path], output: Path, parameters: dict[str, Any]
) -> dict[str, Any]:
    """The work of a job. It is imported in the new process, not in the server."""
    from app.engines.adapters.standard_engine import StandardPdfEngine
    from app.engines.conversion.manager import conversion_manager

    if conversion_manager.supports_tool(tool_id):
        import asyncio

        done = asyncio.run(
            conversion_manager.execute_conversion(tool_id, inputs, output, parameters)
        )
        return {
            "toolId": tool_id,
            "outputFormat": done.output_format,
            "pageCount": done.page_count,
            "warnings": done.warnings,
            "metadata": done.metadata,
            "fidelityCapabilities": done.fidelity_capabilities,
        }
    return StandardPdfEngine().run(tool_id, inputs, output, parameters)
