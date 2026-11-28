from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CatalogEntry, Datasource
from app.llm.mock import MockProvider
from app.llm.router import LLMRouter
from app.pipeline.ask import AskPipeline, SQLGeneration
from app.pipeline.chart import ChartHint

T = TypeVar("T", bound=BaseModel)


class SequenceMockProvider(MockProvider):
    def __init__(self, seq: list[SQLGeneration]) -> None:
        super().__init__(name="mock", model="mock-seq", embed_dim=768)
        self._seq = list(seq)
        self.calls = 0

    async def generate_json(self, system: str, user: str, schema: type[T]) -> T:
        self.calls += 1
        item = self._seq.pop(0)
        return schema.model_validate(item.model_dump())


async def _seed_ds(db: AsyncSession) -> Datasource:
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


async def test_ask_happy_path(db_session: AsyncSession) -> None:
    ds = await _seed_ds(db_session)
    provider = SequenceMockProvider(
        [
            SQLGeneration(
                sql="SELECT COUNT(*) AS total_orders FROM orders",
                explanation="Counts all orders.",
                chart=ChartHint(type="number"),
            )
        ]
    )
    router = LLMRouter([provider], embed_provider=provider)
    res = await AskPipeline(router).run(
        db_session,
        question="How many orders?",
        datasource_id=ds.id,
        datasource_kind="builtin",
        schema_name="olist",
        user_id=None,
    )
    assert res.status == "ok"
    assert res.attempts == 1
    assert res.row_count == 1
    assert res.chart_spec.type == "number"
    assert provider.calls == 1


async def test_ask_bad_column_repairs_and_succeeds(db_session: AsyncSession) -> None:
    ds = await _seed_ds(db_session)
    provider = SequenceMockProvider(
        [
            SQLGeneration(
                sql="SELECT nonexistent_col FROM orders LIMIT 5",
                explanation="Bad column attempt.",
            ),
            SQLGeneration(
                sql="SELECT COUNT(*) AS total_orders FROM orders",
                explanation="Repaired count.",
            ),
        ]
    )
    router = LLMRouter([provider], embed_provider=provider)
    res = await AskPipeline(router).run(
        db_session,
        question="How many orders?",
        datasource_id=ds.id,
        datasource_kind="builtin",
        schema_name="olist",
        user_id=None,
    )
    assert res.status == "ok"
    assert res.attempts == 2
    assert provider.calls == 2


async def test_ask_bad_twice_returns_query_failed(db_session: AsyncSession) -> None:
    ds = await _seed_ds(db_session)
    provider = SequenceMockProvider(
        [
            SQLGeneration(sql="SELECT bad_col_1 FROM orders"),
            SQLGeneration(sql="SELECT bad_col_2 FROM orders"),
        ]
    )
    router = LLMRouter([provider], embed_provider=provider)
    res = await AskPipeline(router).run(
        db_session,
        question="Bad query",
        datasource_id=ds.id,
        datasource_kind="builtin",
        schema_name="olist",
        user_id=None,
    )
    assert res.status == "error"
    assert res.error_code == "QUERY_FAILED"
    assert res.attempts == 2


async def test_ask_delete_from_model_rejected_without_repair(db_session: AsyncSession) -> None:
    ds = await _seed_ds(db_session)
    provider = SequenceMockProvider(
        [
            SQLGeneration(sql="DELETE FROM orders"),
            SQLGeneration(sql="SELECT 1"),  # must NOT be called
        ]
    )
    router = LLMRouter([provider], embed_provider=provider)
    res = await AskPipeline(router).run(
        db_session,
        question="Delete all orders",
        datasource_id=ds.id,
        datasource_kind="builtin",
        schema_name="olist",
        user_id=None,
    )
    assert res.status == "error"
    assert res.error_code == "SQL_REJECTED"
    assert res.attempts == 1
    assert provider.calls == 1


async def test_ask_cannot_answer(db_session: AsyncSession) -> None:
    ds = await _seed_ds(db_session)
    provider = SequenceMockProvider(
        [
            SQLGeneration(
                sql=None,
                explanation="Weather data is not in Olist.",
                cannot_answer=True,
            )
        ]
    )
    router = LLMRouter([provider], embed_provider=provider)
    res = await AskPipeline(router).run(
        db_session,
        question="What is the weather in Tokyo?",
        datasource_id=ds.id,
        datasource_kind="builtin",
        schema_name="olist",
        user_id=None,
    )
    assert res.status == "error"
    assert res.error_code == "CANNOT_ANSWER"
