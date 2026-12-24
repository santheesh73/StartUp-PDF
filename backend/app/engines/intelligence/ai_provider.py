"""AI Provider Abstraction for AI Summarizer & Translate PDF.

Enforces explicit user consent, environment-only API credentials,
input size bounds, timeouts, and honest unavailability errors when no
provider credentials are configured. Never fabricates AI output.
"""

from abc import ABC, abstractmethod
from typing import Any

import httpx

from app.core.config import settings
from app.engines.pdf.document import open_document
from app.engines.pdf.images import Renderer


class AiConsentRequiredError(ValueError):
    """Raised when user has not explicitly consented to external AI processing."""


class AiProviderUnavailableError(RuntimeError):
    """Raised when no AI provider or API credentials are configured."""


class BaseAiProvider(ABC):
    """Abstract provider interface for document summarization and translation."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    async def summarize(self, text: str, max_words: int = 250) -> str: ...

    @abstractmethod
    async def translate(self, text: str, target_language: str) -> str: ...


class OpenAiCompatibleAiProvider(BaseAiProvider):
    """OpenAI-compatible chat completions adapter using httpx."""

    def __init__(self, api_key: str, model: str, base_url: str, timeout_sec: int = 30) -> None:
        self._api_key = api_key
        self._model = model or "gpt-4o-mini"
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self._timeout = timeout_sec

    @property
    def provider_name(self) -> str:
        return f"openai-compatible ({self._model})"

    async def _chat(self, system_prompt: str, user_text: str) -> str:
        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0.2,
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code == 429:
                raise RuntimeError("AI provider rate limit exceeded; retry later.")
            resp.raise_for_status()
            data = resp.json()
            return str(data["choices"][0]["message"]["content"]).strip()

    async def summarize(self, text: str, max_words: int = 250) -> str:
        return await self._chat(
            f"Summarize the following PDF document faithfully in under {max_words} words. "
            "Do not invent facts not present in the source text.",
            text,
        )

    async def translate(self, text: str, target_language: str) -> str:
        return await self._chat(
            f"Translate the following PDF document text accurately into {target_language}. "
            "Preserve section headings and factual meaning.",
            text,
        )


def get_ai_provider() -> BaseAiProvider:
    """Resolve configured AI provider from environment; never use hardcoded keys."""
    provider = settings.AI_PROVIDER.strip().lower()
    api_key = settings.AI_API_KEY.strip()
    if provider in ("", "none", "disabled") or not api_key:
        raise AiProviderUnavailableError(
            "AI provider is not configured. Set AI_PROVIDER and AI_API_KEY in environment."
        )
    return OpenAiCompatibleAiProvider(
        api_key=api_key,
        model=settings.AI_MODEL,
        base_url=settings.AI_BASE_URL,
        timeout_sec=settings.AI_TIMEOUT_SECONDS,
    )


async def extract_and_validate_ai_input(
    pdf_bytes: bytes, user_consent: bool
) -> tuple[str, int]:
    """Verify explicit consent and extract bounded text for AI inference."""
    if not user_consent:
        raise AiConsentRequiredError(
            "Explicit userConsent=true is required before sending document text to an AI provider."
        )
    with open_document(pdf_bytes) as pdf, Renderer(pdf_bytes) as renderer:
        pages_text = [renderer.text(index) for index in range(len(pdf.pages))]
    joined = "\n\n".join(
        f"[Page {i + 1}]\n{txt.strip()}" for i, txt in enumerate(pages_text) if txt.strip()
    )
    if not joined:
        raise ValueError(
            "Document contains no extractable text layer; run OCR before AI processing."
        )
    if len(joined) > settings.AI_MAX_INPUT_CHARS:
        joined = joined[: settings.AI_MAX_INPUT_CHARS]
    return joined, len(pages_text)
