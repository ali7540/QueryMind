import asyncio
import random
from typing import Literal, TypeVar

from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.llm.base import LLMProvider, LLMResult, ProviderError
from app.llm.gemini import GeminiProvider
from app.llm.mock import MockProvider
from app.llm.ollama import OllamaProvider

T = TypeVar("T", bound=BaseModel)
logger = get_logger(__name__)

_last_llm_status: Literal["ok", "degraded", "unknown"] = "unknown"


def get_llm_health_status() -> Literal["ok", "degraded", "unknown"]:
    """Return the LLM health status based on recent router outcomes."""
    return _last_llm_status


def build_providers(settings: Settings) -> tuple[list[LLMProvider], LLMProvider | None]:
    """Build ordered generation providers and the single embedding provider from Settings."""
    providers: list[LLMProvider] = []
    embed_provider: LLMProvider | None = None

    for raw_name in settings.llm_provider_chain.split(","):
        name = raw_name.strip()
        if not name:
            continue
        if name == "gemini":
            p: LLMProvider = GeminiProvider(
                name="gemini",
                api_key=settings.gemini_api_key,
                model=settings.gemini_model,
                embed_model=settings.gemini_embed_model,
                embed_dim=settings.embed_dim,
            )
            providers.append(p)
            if embed_provider is None:
                embed_provider = p
        elif name == "gemini_fallback":
            providers.append(
                GeminiProvider(
                    name="gemini_fallback",
                    api_key=settings.gemini_api_key,
                    model=settings.gemini_fallback_model,
                    embed_model=settings.gemini_embed_model,
                    embed_dim=settings.embed_dim,
                )
            )
        elif name == "ollama":
            if settings.ollama_enabled:
                providers.append(
                    OllamaProvider(
                        name="ollama",
                        base_url=settings.ollama_url,
                        model=settings.ollama_model,
                    )
                )
        elif name == "mock":
            m: LLMProvider = MockProvider(embed_dim=settings.embed_dim)
            providers.append(m)
            if embed_provider is None:
                embed_provider = m
        else:
            logger.warning("unknown_llm_provider", provider=name)

    if embed_provider is None and settings.gemini_api_key:
        embed_provider = GeminiProvider(
            name="gemini",
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            embed_model=settings.gemini_embed_model,
            embed_dim=settings.embed_dim,
        )

    return providers, embed_provider


class LLMRouter:
    """Routes LLM calls across configured providers with retry and fallback."""

    def __init__(
        self,
        providers: list[LLMProvider],
        *,
        embed_provider: LLMProvider | None = None,
        timeout_s: float = 25.0,
        backoff_range: tuple[float, float] = (0.5, 1.5),
    ) -> None:
        self.providers = providers
        self.embed_provider = embed_provider
        self.timeout_s = timeout_s
        self.backoff_range = backoff_range

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "LLMRouter":
        cfg = settings or get_settings()
        providers, embed_provider = build_providers(cfg)
        return cls(
            providers,
            embed_provider=embed_provider,
            timeout_s=float(cfg.llm_timeout_s),
        )

    async def generate_json(self, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        global _last_llm_status
        for idx, provider in enumerate(self.providers):
            for attempt in range(2):
                try:
                    data = await asyncio.wait_for(
                        provider.generate_json(system, user, schema),
                        timeout=self.timeout_s,
                    )
                    _last_llm_status = "ok" if idx == 0 else "degraded"
                    return LLMResult(data=data, provider=provider.name, model=provider.model)
                except TimeoutError:
                    logger.warning(
                        "llm_provider_timeout",
                        provider=provider.name,
                        model=provider.model,
                        attempt=attempt + 1,
                    )
                    if attempt == 0:
                        await asyncio.sleep(random.uniform(*self.backoff_range))
                        continue
                    break
                except ProviderError as exc:
                    if not exc.retryable:
                        logger.error(
                            "llm_provider_non_retryable_error",
                            provider=provider.name,
                            model=provider.model,
                            status_code=exc.status_code,
                            error=exc.message,
                        )
                        break
                    logger.warning(
                        "llm_provider_retryable_error",
                        provider=provider.name,
                        model=provider.model,
                        status_code=exc.status_code,
                        attempt=attempt + 1,
                        error=exc.message,
                    )
                    if attempt == 0:
                        await asyncio.sleep(random.uniform(*self.backoff_range))
                        continue
                    break

        _last_llm_status = "degraded"
        raise AppError(
            "All LLM providers are temporarily unavailable.",
            code="LLM_UNAVAILABLE",
            status_code=503,
        )

    async def embed(
        self, texts: list[str], task: Literal["document", "query"]
    ) -> list[list[float]]:
        if self.embed_provider is None:
            raise AppError(
                "No embedding provider is configured.",
                code="LLM_UNAVAILABLE",
                status_code=503,
            )
        try:
            return await asyncio.wait_for(
                self.embed_provider.embed(texts, task),
                timeout=self.timeout_s,
            )
        except (TimeoutError, ProviderError) as exc:
            logger.error(
                "llm_embed_failed",
                provider=self.embed_provider.name,
                error=str(exc),
            )
            raise AppError(
                "Embedding service is temporarily unavailable.",
                code="LLM_UNAVAILABLE",
                status_code=503,
            ) from exc
