"""Base contracts, data transfer models, and exceptions for Document Conversion Subsystem."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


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
