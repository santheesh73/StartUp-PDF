"""Base contracts, data transfer models, and exceptions for Document Conversion Subsystem."""

import asyncio
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar

T = TypeVar("T")

REDUCED_FIDELITY_WARNING = (
    "reduced_fidelity: The full conversion engine is not installed on this server. Only basic "
    "text was converted; images, styling and non-Latin characters may be missing."
)


class ConversionError(Exception):
    """Base exception for all document conversion failures."""
    pass


class InputValidationError(ConversionError):
    """Raised when an input document fails format, security, or readability validation."""
    pass


class OutputValidationError(ConversionError):
    """Raised when generated output artifact fails format or structural invariant checks."""
    pass


class SecurityViolationError(ConversionError):
    """Raised when an input contains SSRF, unsafe URLs, macros, or malicious structures."""
    pass


def require_single_source(source_paths: list[Path], tool_id: str) -> Path:
    """Return the only input file; refuse several rather than silently ignoring some."""
    if len(source_paths) != 1:
        raise InputValidationError(
            f"{tool_id} converts exactly one file per job, but {len(source_paths)} were provided."
        )
    return source_paths[0]


async def run_cancellable(work: Callable[[threading.Event], T]) -> T:
    """Run blocking work in a thread; the event is set when the job is cancelled."""
    stop = threading.Event()
    try:
        return await asyncio.to_thread(work, stop)
    except asyncio.CancelledError:
        stop.set()
        raise


@dataclass
class ConversionResult:
    """Result payload returned by conversion engines."""
    output_path: Path
    output_format: str
    page_count: int
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    fidelity_capabilities: list[str] = field(default_factory=list)


class BaseConverter(ABC):
    """Abstract interface defining document conversion adapters."""

    @property
    @abstractmethod
    def tool_id(self) -> str:
        """Canonical tool identifier (e.g. 'word-to-pdf')."""
        pass

    @property
    @abstractmethod
    def source_formats(self) -> list[str]:
        """List of supported input extensions (e.g. ['.docx', '.doc'])."""
        pass

    @property
    @abstractmethod
    def target_format(self) -> str:
        """Target output extension (e.g. '.pdf')."""
        pass

    @property
    @abstractmethod
    def mime_type(self) -> str:
        """MIME type of output artifact."""
        pass

    @abstractmethod
    def validate_input(self, source_path: Path) -> None:
        """Inspect and validate input file before executing transformation."""
        pass

    @abstractmethod
    async def convert(
        self,
        source_paths: list[Path],
        output_path: Path,
        parameters: dict[str, Any],
    ) -> ConversionResult:
        """Execute document conversion with resource limits and invariant guarantees."""
        pass

    @abstractmethod
    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        """Perform deep structural validation on generated output artifact."""
        pass
