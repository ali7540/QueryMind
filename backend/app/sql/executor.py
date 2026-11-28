import re
import time
import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.logging import get_logger
from app.db.engines import analyst_engine
from app.db.models import QueryAudit
from app.sql.serialize import JsonScalar, serialize_result
from app.sql.validator import ValidatedSQL

logger = get_logger(__name__)
_SCHEMA_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


@dataclass(frozen=True)
class ExecutionResult:
    columns: list[dict[str, str]]
    rows: list[list[JsonScalar]]
    row_count: int
    truncated: bool
    duration_ms: int


def _sanitize_db_error(msg: str) -> str:
    first_line = msg.strip().splitlines()[0] if msg.strip() else "Database error"
    return first_line[:300]


async def record_rejected_audit(
    app_db: AsyncSession,
    *,
    user_id: uuid.UUID | None,
    datasource_id: uuid.UUID,
    source: Literal["llm", "user", "eval"],
    sql_original: str,
    reason_code: str,
) -> None:
    """Write a rejected query audit row to app.query_audit."""
    app_db.add(
        QueryAudit(
            user_id=user_id,
            datasource_id=datasource_id,
            source=source,
            sql_original=sql_original,
            sql_executed=None,
            allowed=False,
            reason_code=reason_code,
        )
    )
    await app_db.commit()


async def execute_sql(
    validated: ValidatedSQL,
    *,
    schema_name: str,
    max_rows: int = 500,
    timeout_ms: int = 5000,
    app_db: AsyncSession,
    user_id: uuid.UUID | None,
    datasource_id: uuid.UUID,
    source: Literal["llm", "user", "eval"],
    sql_original: str,
) -> ExecutionResult:
    """Execute ValidatedSQL read-only as analyst_ro and write an audit row."""
    if not isinstance(validated, ValidatedSQL):
        raise TypeError("execute_sql only accepts ValidatedSQL instances.")
    if not _SCHEMA_RE.match(schema_name):
        raise ValueError(f"Unsafe schema name: {schema_name!r}")

    start = time.perf_counter()
    try:
        async with analyst_engine.connect() as conn:
            await conn.execute(text("BEGIN READ ONLY"))
            try:
                await conn.execute(text(f"SET LOCAL statement_timeout = {int(timeout_ms)}"))
                await conn.execute(
                    text(f"SET LOCAL idle_in_transaction_session_timeout = {int(timeout_ms) * 2}")
                )
                await conn.execute(text(f'SET LOCAL search_path = "{schema_name}"'))
                result = await conn.execute(text(validated.sql))
                keys = list(result.keys())
                raw_rows = [tuple(r) for r in result.fetchmany(max_rows + 1)]
            finally:
                await conn.execute(text("ROLLBACK"))
    except DBAPIError as exc:
        duration_ms = int((time.perf_counter() - start) * 1000)
        err_str = str(exc.orig or exc)
        is_timeout = "statement timeout" in err_str.lower() or "querycanceled" in err_str.lower()
        sanitized = "QUERY_TIMEOUT" if is_timeout else _sanitize_db_error(err_str)

        app_db.add(
            QueryAudit(
                user_id=user_id,
                datasource_id=datasource_id,
                source=source,
                sql_original=sql_original,
                sql_executed=validated.sql,
                allowed=True,
                duration_ms=duration_ms,
                db_error=sanitized,
            )
        )
        await app_db.commit()

        if is_timeout:
            raise AppError(
                "Query exceeded the execution time limit.",
                code="QUERY_TIMEOUT",
                status_code=422,
            ) from exc
        raise AppError(
            "Query failed during execution.",
            code="QUERY_FAILED",
            status_code=422,
            details={"db_error": sanitized},
        ) from exc

    duration_ms = int((time.perf_counter() - start) * 1000)
    truncated = len(raw_rows) > max_rows
    trimmed = raw_rows[:max_rows]
    columns, rows = serialize_result(keys, trimmed)

    app_db.add(
        QueryAudit(
            user_id=user_id,
            datasource_id=datasource_id,
            source=source,
            sql_original=sql_original,
            sql_executed=validated.sql,
            allowed=True,
            duration_ms=duration_ms,
            row_count=len(rows),
        )
    )
    await app_db.commit()

    return ExecutionResult(
        columns=columns,
        rows=rows,
        row_count=len(rows),
        truncated=truncated,
        duration_ms=duration_ms,
    )
