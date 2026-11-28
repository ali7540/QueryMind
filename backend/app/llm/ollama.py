from typing import Any, Literal, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.llm.base import ProviderError

T = TypeVar("T", bound=BaseModel)


class OllamaProvider:
    """Local Ollama provider using /api/chat with JSON format."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        name: str = "ollama",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.name = name
        self.model = model
        self.base_url = base_url.rstrip("/")
        self._transport = transport

    async def generate_json(self, system: str, user: str, schema: type[T]) -> T:
        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url, transport=self._transport
            ) as client:
                response = await client.post("/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderError(f"Ollama timeout: {exc}", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Ollama transport error: {exc}", retryable=True) from exc

        if response.status_code != 200:
            retryable = response.status_code == 429 or response.status_code >= 500
            raise ProviderError(
                f"Ollama HTTP {response.status_code}: {response.text}",
                retryable=retryable,
                status_code=response.status_code,
            )

        try:
            data = response.json()
            content = data["message"]["content"]
            return schema.model_validate_json(content)
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise ProviderError(f"Invalid JSON from Ollama: {exc}", retryable=True) from exc

    async def embed(
        self, texts: list[str], task: Literal["document", "query"]
    ) -> list[list[float]]:
        raise ProviderError(
            "Cross-provider embeddings are not supported on Ollama.",
            retryable=False,
        )
