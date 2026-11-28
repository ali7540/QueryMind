from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.conversations import get_llm_router
from app.db.models import Datasource, QueryAudit
from app.llm.mock import MockProvider
from app.llm.router import LLMRouter
from app.main import app
from app.pipeline.explain import ExplanationOut


async def _register(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "name": email.split("@")[0]},
    )
    assert res.status_code == 201
    return str(res.json()["access_token"])


async def _seed_ds(db: AsyncSession) -> Datasource:
    ds = Datasource(
        owner_id=None,
        name="Olist",
        kind="builtin",
        schema_name="olist",
        status="ready",
    )
    db.add(ds)
    await db.commit()
    return ds


async def test_query_run_validates_and_rejects_hostile_edit(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    ds = await _seed_ds(db_session)
    token = await _register(client, "qrun@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    ok = await client.post(
        "/api/query/run",
        json={"datasource_id": str(ds.id), "sql": "SELECT order_status FROM orders LIMIT 3"},
        headers=headers,
    )
    assert ok.status_code == 200
    assert ok.json()["row_count"] == 3

    bad = await client.post(
        "/api/query/run",
        json={"datasource_id": str(ds.id), "sql": "DELETE FROM orders"},
        headers=headers,
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "SQL_REJECTED"


async def test_query_explain_never_executes(client: AsyncClient, db_session: AsyncSession) -> None:
    ds = await _seed_ds(db_session)
    token = await _register(client, "qexp@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    mock = MockProvider(
        default_response=ExplanationOut(explanation="This query counts all orders.")
    )
    app.dependency_overrides[get_llm_router] = lambda: LLMRouter([mock], embed_provider=mock)
    try:
        res = await client.post(
            "/api/query/explain",
            json={"datasource_id": str(ds.id), "sql": "SELECT COUNT(*) FROM orders"},
            headers=headers,
        )
        assert res.status_code == 200
        assert "counts all orders" in res.json()["explanation"]

        # Confirm zero executions recorded in query_audit
        audits = (
            (
                await db_session.execute(
                    select(QueryAudit).where(
                        QueryAudit.datasource_id == ds.id, QueryAudit.allowed.is_(True)
                    )
                )
            )
            .scalars()
            .all()
        )
        assert audits == []
    finally:
        app.dependency_overrides.pop(get_llm_router, None)


async def test_query_download_csv(client: AsyncClient, db_session: AsyncSession) -> None:
    ds = await _seed_ds(db_session)
    token = await _register(client, "qdl@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    res = await client.post(
        "/api/query/download",
        json={"datasource_id": str(ds.id), "sql": "SELECT order_id FROM orders LIMIT 5"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    lines = res.text.strip().splitlines()
    assert lines[0] == "order_id"
    assert len(lines) == 6


async def test_saved_queries_per_user(client: AsyncClient, db_session: AsyncSession) -> None:
    ds = await _seed_ds(db_session)
    token_a = await _register(client, "sqa@example.com")
    token_b = await _register(client, "sqb@example.com")

    created = await client.post(
        "/api/saved-queries",
        json={
            "title": "Order count",
            "question": "How many orders?",
            "sql": "SELECT COUNT(*) FROM orders",
            "datasource_id": str(ds.id),
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert created.status_code == 201
    sq_id = created.json()["id"]

    # User B cannot see or delete User A's saved query
    list_b = await client.get("/api/saved-queries", headers={"Authorization": f"Bearer {token_b}"})
    assert list_b.status_code == 200
    assert list_b.json() == []

    del_b = await client.delete(
        f"/api/saved-queries/{sq_id}", headers={"Authorization": f"Bearer {token_b}"}
    )
    assert del_b.status_code == 404

    del_a = await client.delete(
        f"/api/saved-queries/{sq_id}", headers={"Authorization": f"Bearer {token_a}"}
    )
    assert del_a.status_code == 204
