import json

import httpx
import pytest
from pydantic import BaseModel

from app.core.errors import AppError
from app.llm.base import ProviderError
from app.llm.mock import MockProvider
from app.llm.ollama import OllamaProvider
from app.llm.router import LLMRouter


class SampleOut(BaseModel):
    answer: str


async def test_429_retries_once_then_falls_back_to_next_provider() -> None:
    calls: list[str] = []

    def handler_429(request: httpx.Request) -> httpx.Response:
        calls.append("primary")
        return httpx.Response(429, text="rate limited")

    primary = OllamaProvider(
        name="primary",
        base_url="http://mock-ollama",
        model="m-primary",
        transport=httpx.MockTransport(handler_429),
    )
    fallback = MockProvider(
        name="fallback",
        model="m-fallback",
        default_response=SampleOut(answer="ok"),
    )

    router = LLMRouter([primary, fallback], backoff_range=(0.0, 0.0))
    res = await router.generate_json("sys", "hello", SampleOut)

    assert len(calls) == 2  # initial + 1 retry on 429
    assert res.provider == "fallback"
    assert res.model == "m-fallback"
    assert res.data.answer == "ok"


async def test_invalid_json_retries_once_and_succeeds() -> None:
    attempt = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempt
        attempt += 1
        if attempt == 1:
            return httpx.Response(200, json={"message": {"content": "not-json"}})
        return httpx.Response(200, json={"message": {"content": json.dumps({"answer": "fixed"})}})

    provider = OllamaProvider(
        name="ollama",
        base_url="http://mock-ollama",
        model="qwen-test",
        transport=httpx.MockTransport(handler),
    )
    router = LLMRouter([provider], backoff_range=(0.0, 0.0))
    res = await router.generate_json("sys", "q", SampleOut)

    assert attempt == 2
    assert res.provider == "ollama"
    assert res.model == "qwen-test"
    assert res.data.answer == "fixed"


async def test_400_non_retryable_skips_retry_and_moves_to_next() -> None:
    calls = 0

    def handler_400(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, text="bad request")

    p1 = OllamaProvider(
        name="p1",
        base_url="http://mock-ollama",
        model="m1",
        transport=httpx.MockTransport(handler_400),
    )
    p2 = MockProvider(name="p2", model="m2", default_response=SampleOut(answer="recovered"))
    router = LLMRouter([p1, p2], backoff_range=(0.0, 0.0))
    res = await router.generate_json("sys", "q", SampleOut)

    assert calls == 1  # no retry on 400
    assert res.provider == "p2"
    assert res.model == "m2"


async def test_all_providers_fail_raises_llm_unavailable() -> None:
    p1 = MockProvider(
        name="p1",
        model="m1",
        default_response=ProviderError("boom1", retryable=True, status_code=500),
    )
    p2 = MockProvider(
        name="p2",
        model="m2",
        default_response=ProviderError("boom2", retryable=False, status_code=403),
    )
    router = LLMRouter([p1, p2], backoff_range=(0.0, 0.0))

    with pytest.raises(AppError) as exc_info:
        await router.generate_json("sys", "q", SampleOut)

    assert exc_info.value.code == "LLM_UNAVAILABLE"
    assert exc_info.value.status_code == 503


async def test_mock_provider_embed_dimension() -> None:
    mock = MockProvider(embed_dim=768)
    vecs = await mock.embed(["orders", "customers"], task="document")
    assert len(vecs) == 2
    assert len(vecs[0]) == 768
    assert isinstance(vecs[0][0], float)
    assert any(v != 0.0 for v in vecs[0])
