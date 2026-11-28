import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.models import QueryAudit
from app.sql.executor import execute_sql, record_rejected_audit
from app.sql.validator import validate_sql


async def test_executor_refuses_plain_string(db_session: AsyncSession) -> None:
    with pytest.raises(TypeError):
        await execute_sql(
            "SELECT 1",  # type: ignore[arg-type]
            schema_name="olist",
            app_db=db_session,
            user_id=None,
            datasource_id=uuid.uuid4(),
            source="user",
            sql_original="SELECT 1",
        )


async def test_executor_types_truncation_and_audit(db_session: AsyncSession) -> None:
    ds_id = uuid.uuid4()
    raw_sql = (
        "SELECT order_id, order_purchase_timestamp, 12.34::numeric AS amt "
        "FROM orders ORDER BY order_id LIMIT 5"
    )
    validated = validate_sql(raw_sql, allowed_schema="olist", max_rows=5)
    res = await execute_sql(
        validated,
        schema_name="olist",
        max_rows=3,
        timeout_ms=5000,
        app_db=db_session,
        user_id=None,
        datasource_id=ds_id,
        source="llm",
        sql_original=raw_sql,
    )
    assert res.row_count == 3
    assert res.truncated is True
    assert [c["name"] for c in res.columns] == ["order_id", "order_purchase_timestamp", "amt"]
    assert res.columns[1]["type"] == "date"
    assert res.columns[2]["type"] == "number"
    assert isinstance(res.rows[0][1], str)  # ISO date string
    assert isinstance(res.rows[0][2], float)  # Decimal -> float

    audit = (
        await db_session.execute(select(QueryAudit).where(QueryAudit.datasource_id == ds_id))
    ).scalar_one()
    assert audit.allowed is True
    assert audit.row_count == 3
    assert audit.sql_executed == validated.sql


async def test_executor_timeout_and_rejected_audit(db_session: AsyncSession) -> None:
    ds_id = uuid.uuid4()
    # Heavy cross-join with 5ms timeout triggers QUERY_TIMEOUT
    raw_sql = "SELECT COUNT(*) FROM geolocation a CROSS JOIN geolocation b"
    validated = validate_sql(raw_sql, allowed_schema="olist", max_rows=10)
    with pytest.raises(AppError) as exc_info:
        await execute_sql(
            validated,
            schema_name="olist",
            max_rows=10,
            timeout_ms=5,
            app_db=db_session,
            user_id=None,
            datasource_id=ds_id,
            source="user",
            sql_original=raw_sql,
        )
    assert exc_info.value.code == "QUERY_TIMEOUT"

    await record_rejected_audit(
        db_session,
        user_id=None,
        datasource_id=ds_id,
        source="llm",
        sql_original="DROP TABLE orders",
        reason_code="NOT_SELECT",
    )
    audits = (
        (
            await db_session.execute(
                select(QueryAudit).where(QueryAudit.datasource_id == ds_id).order_by(QueryAudit.id)
            )
        )
        .scalars()
        .all()
    )
    assert len(audits) == 2
    assert audits[0].db_error == "QUERY_TIMEOUT"
    assert audits[1].allowed is False
    assert audits[1].reason_code == "NOT_SELECT"
