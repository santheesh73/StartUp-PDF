"""The canonical tool catalog (contracts/tool-catalog.json). There is no fallback copy."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import settings


class CatalogError(RuntimeError):
    """The tool catalog is missing or unusable."""


def catalog_path() -> Path:
    if settings.CATALOG_PATH:
        return Path(settings.CATALOG_PATH)
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "contracts" / "tool-catalog.json"
        if candidate.is_file():
            return candidate
    raise CatalogError("contracts/tool-catalog.json was not found. Set CATALOG_PATH.")


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, dict[str, Any]]:
    """Return every tool by ID. Raises CatalogError if the file is missing or invalid."""
    path = catalog_path()
    try:
        tools = json.loads(path.read_text(encoding="utf-8"))["tools"]
        catalog = {str(t["id"]): dict(t) for t in tools}
        for tool in catalog.values():
            tool["platformStatus"]["server"]
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise CatalogError(f"The tool catalog at {path} cannot be used: {err}") from err
    if not catalog:
        raise CatalogError(f"The tool catalog at {path} is empty.")
    return catalog


def server_status(tool_id: str) -> str | None:
    """Status of a tool on this server, or None for an unknown tool."""
    tool = load_catalog().get(tool_id)
    return None if tool is None else str(tool["platformStatus"]["server"])
