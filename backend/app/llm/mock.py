import hashlib
import math
from typing import Literal, TypeVar

from pydantic import BaseModel

from app.llm.base import ProviderError

T = TypeVar("T", bound=BaseModel)


class MockProvider:
    """Deterministic scripted LLM provider for tests."""

    def __init__(
        self,
        *,
        name: str = "mock",
        model: str = "mock-v1",
        responses: dict[str, BaseModel | Exception] | None = None,
        default_response: BaseModel | None = None,
        embed_dim: int = 768,
    ) -> None:
        self.name = name
        self.model = model
        self.responses = responses or {}
        self.default_response = default_response
        self.embed_dim = embed_dim

    async def generate_json(self, system: str, user: str, schema: type[T]) -> T:
        matched: BaseModel | Exception | None = None
        for key, val in self.responses.items():
            if key in user:
                matched = val
                break

        if matched is None:
            matched = self.default_response

        if isinstance(matched, Exception):
            raise matched
        if matched is None:
            if "sql" in getattr(schema, "model_fields", {}):
                return schema.model_validate(
                    {
                        "sql": "SELECT COUNT(*) AS total_orders FROM orders",
                        "explanation": "Mock response.",
                        "assumptions": [],
                        "chart": {"type": "number"},
                        "cannot_answer": False,
                    }
                )
            raise ProviderError(
                f"No mock response configured for prompt: {user[:80]}", retryable=False
            )
        return schema.model_validate(matched.model_dump())

    async def embed(
        self, texts: list[str], task: Literal["document", "query"]
    ) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            digest = hashlib.sha256(f"{task}:{text}".encode()).digest()
            raw = [((digest[i % len(digest)] / 255.0) * 2.0 - 1.0) for i in range(self.embed_dim)]
            norm = math.sqrt(sum(v * v for v in raw)) or 1.0
            vectors.append([v / norm for v in raw])
        return vectors
