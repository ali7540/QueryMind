from typing import TypeVar

from httpx import AsyncClient
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.conversations import get_llm_router
from app.db.models import CatalogEntry, Datasource, Message
from app.llm.mock import MockProvider
from app.llm.router import LLMRouter
from app.main import app
from app.pipeline.ask import SQLGeneration
from app.pipeline.chart import ChartHint

T = TypeVar("T", bound=BaseModel)


class RecordingMockProvider(MockProvider):
    def __init__(self) -> None:
        super().__init__(name="mock", model="mock-rec", embed_dim=768)
        self.user_prompts: list[str] = []

    async def generate_json(self, system: str, user: str, schema: type[T]) -> T:
        self.user_prompts.append(user)
        return schema.model_validate(
            SQLGeneration(
                sql="SELECT order_id FROM orders ORDER BY order_id LIMIT 60",
                explanation="Lists order IDs.",
                chart=ChartHint(type="table"),
            ).model_dump()
        )


async def _register(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "name": email.split("@")[0]},
    )
    assert res.status_code == 201
    return str(res.json()["access_token"])


async def _seed_olist_ds(db: AsyncSession) -> Datasource:
    ds = Datasource(
        owner_id=None,
        name="Olist",
        kind="builtin",
        schema_name="olist",
        status="ready",
    )
    db.add(ds)
    await db.flush()
    db.add(
        CatalogEntry(
            datasource_id=ds.id,
            table_name="orders",
            column_name=None,
            description="Orders table",
            row_count=99441,
            doc_text="Table orders: one row per order placed.",
            embedding=[0.01] * 768,
        )
    )
    await db.commit()
    return ds


async def test_ask_persists_messages_preview_cap_and_followup_history(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    ds = await _seed_olist_ds(db_session)
    token = await _register(client, "conv1@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    recorder = RecordingMockProvider()
    app.dependency_overrides[get_llm_router] = lambda: LLMRouter(
        [recorder], embed_provider=recorder
    )
    try:
        conv_res = await client.post(
            "/api/conversations",
            json={"datasource_id": str(ds.id)},
            headers=headers,
        )
        assert conv_res.status_code == 201
        conv_id = conv_res.json()["id"]

        ask1 = await client.post(
            f"/api/conversations/{conv_id}/ask",
            json={"question": "Show orders"},
            headers=headers,
        )
        assert ask1.status_code == 200
        body1 = ask1.json()
        assert body1["status"] == "ok"
        assert body1["row_count"] == 60
        assert body1["meta"]["provider"] == "mock"

        # DB preview capped at 50 rows
        assistant_msg = (
            await db_session.execute(select(Message).where(Message.id == body1["id"]))
        ).scalar_one()
        assert assistant_msg.result_preview is not None
        assert len(assistant_msg.result_preview["rows"]) == 50

        # Follow-up includes previous question + SQL in <history>
        ask2 = await client.post(
            f"/api/conversations/{conv_id}/ask",
            json={"question": "Only for 2018"},
            headers=headers,
        )
        assert ask2.status_code == 200
        assert len(recorder.user_prompts) == 2
        assert "<history>" in recorder.user_prompts[1]
        assert "Show orders" in recorder.user_prompts[1]
        assert "SELECT order_id FROM" in recorder.user_prompts[1]
    finally:
        app.dependency_overrides.pop(get_llm_router, None)


async def test_other_users_conversation_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    ds = await _seed_olist_ds(db_session)
    token_a = await _register(client, "usera@example.com")
    token_b = await _register(client, "userb@example.com")

    conv = await client.post(
        "/api/conversations",
        json={"datasource_id": str(ds.id)},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    conv_id = conv.json()["id"]

    res = await client.get(
        f"/api/conversations/{conv_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "NOT_FOUND"


async def test_ask_rate_limit_429(client: AsyncClient, db_session: AsyncSession) -> None:
    ds = await _seed_olist_ds(db_session)
    token = await _register(client, "ratelimit@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    recorder = RecordingMockProvider()
    app.dependency_overrides[get_llm_router] = lambda: LLMRouter(
        [recorder], embed_provider=recorder
    )
    try:
        conv = await client.post(
            "/api/conversations",
            json={"datasource_id": str(ds.id)},
            headers=headers,
        )
        conv_id = conv.json()["id"]

        statuses: list[int] = []
        for i in range(22):
            r = await client.post(
                f"/api/conversations/{conv_id}/ask",
                json={"question": f"q {i}"},
                headers=headers,
            )
            statuses.append(r.status_code)
            if r.status_code == 429:
                assert r.json()["error"]["code"] == "RATE_LIMITED"
                break
        assert 429 in statuses
    finally:
        app.dependency_overrides.pop(get_llm_router, None)
