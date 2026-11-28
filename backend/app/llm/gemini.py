from typing import Literal, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import BaseModel, ValidationError

from app.llm.base import ProviderError

T = TypeVar("T", bound=BaseModel)


class GeminiProvider:
    """Gemini provider backed by the google-genai SDK."""

    def __init__(
        self,
        *,
        name: str,
        api_key: str,
        model: str,
        embed_model: str,
        embed_dim: int,
    ) -> None:
        self.name = name
        self.model = model
        self.embed_model = embed_model
        self.embed_dim = embed_dim
        self._api_key = api_key
        self._client = genai.Client(api_key=api_key)

    async def generate_json(self, system: str, user: str, schema: type[T]) -> T:
        if not self._api_key:
            raise ProviderError(
                "GEMINI_API_KEY is not configured.", retryable=False, status_code=401
            )
        try:
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=user,
                config=genai_types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", None)
            retryable = code is None or code == 429 or code >= 500
            raise ProviderError(str(exc), retryable=retryable, status_code=code) from exc
        except Exception as exc:
            raise ProviderError(f"Gemini request error: {exc}", retryable=True) from exc

        raw_text = response.text or ""
        try:
            return schema.model_validate_json(raw_text)
        except ValidationError as exc:
            raise ProviderError(f"Invalid JSON from {self.name}: {exc}", retryable=True) from exc

    async def embed(
        self, texts: list[str], task: Literal["document", "query"]
    ) -> list[list[float]]:
        if not self._api_key:
            raise ProviderError(
                "GEMINI_API_KEY is not configured.", retryable=False, status_code=401
            )
        task_type = "RETRIEVAL_DOCUMENT" if task == "document" else "RETRIEVAL_QUERY"
        try:
            response = await self._client.aio.models.embed_content(
                model=self.embed_model,
                contents=list(texts),
                config=genai_types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=self.embed_dim,
                ),
            )
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", None)
            retryable = code is None or code == 429 or code >= 500
            raise ProviderError(str(exc), retryable=retryable, status_code=code) from exc
        except Exception as exc:
            raise ProviderError(f"Gemini embed error: {exc}", retryable=True) from exc

        embeddings = response.embeddings or []
        return [list(item.values or []) for item in embeddings]
