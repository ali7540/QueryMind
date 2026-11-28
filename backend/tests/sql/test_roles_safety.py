import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

ANALYST_DSN = "postgresql+asyncpg://analyst_ro:ro_pw@localhost:5432/querymind"


@pytest.fixture
async def ro_engine() -> AsyncEngine:
    """Direct analyst_ro engine against local querymind DB (validator bypassed)."""
    engine = create_async_engine(ANALYST_DSN, poolclass=NullPool)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO olist.category_translation VALUES ('x', 'y')",
        "UPDATE olist.category_translation SET product_category_name_english = 'x'",
        "DELETE FROM olist.category_translation",
        "CREATE TABLE olist.evil (id int)",
        "DROP TABLE olist.orders",
        "SELECT * FROM app.users",
    ],
)
async def test_analyst_ro_cannot_write_or_read_app(ro_engine: AsyncEngine, sql: str) -> None:
    with pytest.raises(DBAPIError):
        async with ro_engine.begin() as conn:
            await conn.execute(text(sql))


async def test_analyst_ro_statement_timeout(ro_engine: AsyncEngine) -> None:
    with pytest.raises(DBAPIError) as exc_info:
        async with ro_engine.begin() as conn:
            await conn.execute(text("SELECT pg_sleep(10)"))
    assert "statement timeout" in str(exc_info.value).lower()


async def test_analyst_ro_can_read_olist(ro_engine: AsyncEngine) -> None:
    async with ro_engine.connect() as conn:
        count = await conn.scalar(text("SELECT COUNT(*) FROM olist.orders"))
    assert count is not None and count > 0
