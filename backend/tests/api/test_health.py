from httpx import ASGITransport, AsyncClient

from app.main import create_app


async def test_health_ok(client: AsyncClient) -> None:
    response = await client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["db"] == "ok"
    assert body["llm"] in {"ok", "degraded", "unknown"}
    assert isinstance(body["version"], str)


async def test_openapi_docs(client: AsyncClient) -> None:
    response = await client.get("/docs")
    assert response.status_code == 200
    assert "QueryMind API" in response.text


async def test_request_id_echoed(client: AsyncClient) -> None:
    response = await client.get("/api/health", headers={"X-Request-ID": "req-abc-123"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req-abc-123"

    auto_response = await client.get("/api/health")
    assert auto_response.status_code == 200
    assert len(auto_response.headers["X-Request-ID"]) > 0


async def test_unhandled_exception_envelope() -> None:
    test_app = create_app()

    @test_app.get("/api/_boom")
    async def boom() -> dict[str, str]:
        raise RuntimeError("sensitive internal traceback detail")

    transport = ASGITransport(app=test_app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/api/_boom", headers={"X-Request-ID": "req-err-1"})

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "req-err-1"
    body = response.json()
    assert body == {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "An unexpected error occurred.",
            "details": {},
        }
    }
    assert "sensitive internal traceback detail" not in response.text
