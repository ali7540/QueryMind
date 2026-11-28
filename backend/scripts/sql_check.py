import asyncio
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.db.engines import AppSessionLocal, analyst_engine, app_engine
from app.db.models import Datasource
from app.sql.executor import execute_sql
from app.sql.validator import validate_sql


async def run_sql_check(raw_sql: str) -> None:
    settings = get_settings()
    async with AppSessionLocal() as db:
        ds = (
            await db.execute(select(Datasource).where(Datasource.schema_name == "olist"))
        ).scalar_one_or_none()
        if ds is None:
            raise RuntimeError("Olist datasource not found.")
        validated = validate_sql(raw_sql, allowed_schema="olist", max_rows=settings.max_rows)
        print(f"Validated SQL: {validated.sql}")
        res = await execute_sql(
            validated,
            schema_name="olist",
            max_rows=settings.max_rows,
            timeout_ms=settings.query_timeout_ms,
            app_db=db,
            user_id=None,
            datasource_id=ds.id,
            source="eval",
            sql_original=raw_sql,
        )
        print(f"Rows: {res.row_count} (truncated={res.truncated}, {res.duration_ms} ms)")
        for row in res.rows[:10]:
            print(" ", row)
    await analyst_engine.dispose()
    await app_engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m scripts.sql_check '<SQL>'")
        sys.exit(1)
    asyncio.run(run_sql_check(sys.argv[1]))
