from abc import ABC, abstractmethod
from typing import Any


class BackendPdfEngine(ABC):
    """Abstract interface defining server-side PDF manipulation engine contracts."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Name and version of the processing engine."""
        pass

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Whether the engine binary/library is present and operational in environment."""
        pass

    @abstractmethod
    def supports_tool(self, tool_id: str) -> bool:
        """Whether this engine supports the specified tool."""
        pass

    @abstractmethod
    async def process_job(
        self,
        tool_id: str,
        input_paths: list[str],
        output_path: str,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute processing job."""
        pass
