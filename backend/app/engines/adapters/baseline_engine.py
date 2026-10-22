from typing import Any

from app.engines.interfaces.engine import BackendPdfEngine


class BaselinePdfEngine(BackendPdfEngine):
    """Phase 1 baseline engine adapter.

    Reflects the true evaluation status of server-side PDF libraries (pikepdf, qpdf, PDFium).
    Rejects processing requests until Phase 2 engine integration.
    """

    @property
    def name(self) -> str:
        return "BaselineEngine (Phase 1 Evaluation Mode)"

    @property
    def is_available(self) -> bool:
        # Honest reporting: engine not wired for production execution in Phase 1
        return False

    def supports_tool(self, tool_id: str) -> bool:
        return False

    async def process_job(
        self,
        tool_id: str,
        input_paths: list[str],
        output_path: str,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        raise NotImplementedError(
            f"Tool '{tool_id}' cannot be executed. PDF engines are currently under evaluation "
            "(documented in docs/engineering/pdf-engine-decision.md). "
            "Native integration is planned."
        )
