from dataclasses import dataclass
from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class ProviderError(Exception):
    """Typed error raised by an LLMProvider."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = True,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.retryable = retryable
        self.status_code = status_code


@dataclass(frozen=True)
class LLMResult[T: BaseModel]:
    """Result from LLMRouter including the winning provider and model."""

    data: T
    provider: str
    model: str


class LLMProvider(Protocol):
    name: str
    model: str

    async def generate_json(self, system: str, user: str, schema: type[T]) -> T:
        """Generate structured JSON validated against `schema`."""
        ...

    async def embed(
        self, texts: list[str], task: Literal["document", "query"]
    ) -> list[list[float]]:
        """Embed a list of texts for document indexing or query retrieval."""
        ...
