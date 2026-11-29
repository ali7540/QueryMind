import io
import re
import uuid
from datetime import date, datetime
from typing import Any

import asyncpg
import pandas as pd
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.db.engines import AppSessionLocal
from app.db.models import Datasource
from app.llm.router import LLMRouter
from app.schema_catalog.builder import TableDescription, build_catalog

logger = get_logger(__name__)

_MAX_COLUMNS = 50
_NON_IDENT_RE = re.compile(r"[^a-z0-9_]+")
_MULTI_UNDER_RE = re.compile(r"_+")


class TableDescriptionLLM(BaseModel):
    table_description: str
    columns: dict[str, str] = Field(default_factory=dict)


def sanitize_identifier(raw: str, *, fallback: str = "col") -> str:
    """Deterministically sanitize a table or column name to ^[a-z_][a-z0-9_]{0,62}$."""
    cleaned = _NON_IDENT_RE.sub("_", raw.strip().lower())
    cleaned = _MULTI_UNDER_RE.sub("_", cleaned).strip("_")
    if not cleaned:
        cleaned = fallback
    if cleaned[0].isdigit():
        cleaned = f"c_{cleaned}"
    return cleaned[:63]


def sanitize_headers(raw_headers: list[str]) -> list[str]:
    """Sanitize and deduplicate CSV column headers."""
    seen: dict[str, int] = {}
    result: list[str] = []
    for idx, raw in enumerate(raw_headers):
        base = sanitize_identifier(str(raw), fallback=f"col_{idx + 1}")
        count = seen.get(base, 0) + 1
        seen[base] = count
        if count == 1:
            result.append(base)
        else:
            suffix = f"_{count}"
            result.append(f"{base[: 63 - len(suffix)]}{suffix}")
    return result


def decode_csv_bytes(raw_bytes: bytes) -> str:
    """Decode CSV bytes as UTF-8 (with BOM) or fall back to latin-1."""
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw_bytes.decode("latin-1")


def infer_column_type_and_values(
    series: pd.Series,
) -> tuple[str, list[Any]]:
    """Infer Postgres column type and convert values for asyncpg COPY."""
    non_null = series.dropna()
    if non_null.empty:
        return "text", [None if pd.isna(v) else str(v) for v in series.tolist()]

    str_vals = [str(v).strip() for v in non_null.tolist()]
    lower_set = {v.lower() for v in str_vals}

    # Boolean
    if lower_set.issubset({"true", "false", "1", "0", "yes", "no"}):
        bool_map = {"true": True, "1": True, "yes": True, "false": False, "0": False, "no": False}
        converted = [
            None if pd.isna(v) else bool_map[str(v).strip().lower()] for v in series.tolist()
        ]
        return "boolean", converted

    # Integer / Numeric
    num = pd.to_numeric(non_null, errors="coerce")
    if not num.isna().any():
        if all(float(x).is_integer() for x in num.tolist()):
            int_vals = [None if pd.isna(v) else int(float(str(v).strip())) for v in series.tolist()]
            if all(-(2**63) <= x < 2**63 for x in int_vals if x is not None):
                return "bigint", int_vals
        float_vals = [None if pd.isna(v) else float(str(v).strip()) for v in series.tolist()]
        return "double precision", float_vals

    # Date / Timestamp
    parsed_dt = pd.to_datetime(non_null, errors="coerce", format="mixed")
    if not parsed_dt.isna().any():
        all_midnight = all(
            ts.hour == 0 and ts.minute == 0 and ts.second == 0 and ts.microsecond == 0
            for ts in parsed_dt.tolist()
        )
        if all_midnight:
            dates: list[date | None] = [
                None if pd.isna(v) else pd.to_datetime(str(v).strip()).date()
                for v in series.tolist()
            ]
            return "date", dates
        timestamps: list[datetime | None] = [
            None if pd.isna(v) else pd.to_datetime(str(v).strip()).to_pydatetime()
            for v in series.tolist()
        ]
        return "timestamp", timestamps

    return "text", [None if pd.isna(v) else str(v) for v in series.tolist()]


def parse_and_validate_csv(
    raw_bytes: bytes,
    *,
    filename: str,
    max_mb: int,
    max_rows: int,
) -> tuple[str, list[str], list[str], list[tuple[Any, ...]]]:
    """Validate CSV limits, sanitize headers, and infer Postgres column types."""
    if not filename.lower().endswith(".csv"):
        raise AppError("Only .csv files are supported.", code="VALIDATION_ERROR", status_code=400)

    if len(raw_bytes) > max_mb * 1024 * 1024:
        raise AppError(
            f"CSV exceeds maximum size of {max_mb} MB.",
            code="FILE_TOO_LARGE",
            status_code=413,
        )

    text_data = decode_csv_bytes(raw_bytes)
    try:
        df = pd.read_csv(io.StringIO(text_data), dtype=str, keep_default_na=True)
    except Exception as exc:
        raise AppError(
            f"Could not parse CSV: {exc}", code="VALIDATION_ERROR", status_code=400
        ) from exc

    if df.empty or len(df.columns) == 0:
        raise AppError("CSV file has no data rows.", code="VALIDATION_ERROR", status_code=400)
    if len(df.columns) > _MAX_COLUMNS:
        raise AppError(
            f"CSV exceeds maximum of {_MAX_COLUMNS} columns.",
            code="VALIDATION_ERROR",
            status_code=400,
        )
    if len(df) > max_rows:
        raise AppError(
            f"CSV exceeds maximum of {max_rows} rows.",
            code="VALIDATION_ERROR",
            status_code=400,
        )

    table_name = sanitize_identifier(filename.rsplit(".", 1)[0], fallback="uploaded_table")
    col_names = sanitize_headers([str(c) for c in df.columns])

    col_types: list[str] = []
    col_data: list[list[Any]] = []
    for idx in range(len(col_names)):
        pg_type, converted = infer_column_type_and_values(df.iloc[:, idx])
        col_types.append(pg_type)
        col_data.append(converted)

    records = [tuple(col_data[c][r] for c in range(len(col_names))) for r in range(len(df))]
    return table_name, col_names, col_types, records


async def create_csv_datasource(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    name: str | None,
    filename: str,
    raw_bytes: bytes,
) -> tuple[Datasource, str, list[str], list[str], list[tuple[Any, ...]]]:
    """Validate upload limits and create a processing Datasource row."""
    settings = get_settings()
    existing_count = (
        await db.scalar(
            select(func.count())
            .select_from(Datasource)
            .where(Datasource.owner_id == user_id, Datasource.kind == "csv")
        )
    ) or 0
    if existing_count >= settings.upload_max_per_user:
        raise AppError(
            f"Upload limit of {settings.upload_max_per_user} CSV data sources reached.",
            code="CONFLICT",
            status_code=409,
        )

    table_name, col_names, col_types, records = parse_and_validate_csv(
        raw_bytes,
        filename=filename,
        max_mb=settings.upload_max_mb,
        max_rows=settings.upload_max_rows,
    )

    schema_name = f"u_{uuid.uuid4().hex[:12]}"
    ds_name = (name or filename.rsplit(".", 1)[0]).strip() or table_name
    ds = Datasource(
        owner_id=user_id,
        name=ds_name,
        kind="csv",
        schema_name=schema_name,
        status="processing",
    )
    db.add(ds)
    await db.commit()
    await db.refresh(ds)
    return ds, table_name, col_names, col_types, records


async def load_csv_into_postgres_and_catalog(
    *,
    datasource_id: uuid.UUID,
    schema_name: str,
    table_name: str,
    col_names: list[str],
    col_types: list[str],
    records: list[tuple[Any, ...]],
    db_override: AsyncSession | None = None,
    router_override: LLMRouter | None = None,
) -> None:
    """Create u_<id> schema, COPY rows, grant analyst_ro, and build catalog."""
    settings = get_settings()
    admin_dsn = settings.admin_database_url.replace("postgresql+asyncpg://", "postgresql://")

    async def _run(db: AsyncSession) -> None:
        try:
            col_defs = ", ".join(f'"{c}" {t}' for c, t in zip(col_names, col_types, strict=True))
            # Create schema + table + COPY via asyncpg
            conn = await asyncpg.connect(admin_dsn)
            try:
                await conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema_name}"')
                await conn.execute(f'CREATE TABLE "{schema_name}"."{table_name}" ({col_defs})')
                await conn.copy_records_to_table(
                    table_name,
                    schema_name=schema_name,
                    columns=col_names,
                    records=records,
                )
                has_ro = await conn.fetchval(
                    "SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analyst_ro')"
                )
                if has_ro:
                    await conn.execute(f'GRANT USAGE ON SCHEMA "{schema_name}" TO analyst_ro')
                    await conn.execute(
                        f'GRANT SELECT ON ALL TABLES IN SCHEMA "{schema_name}" TO analyst_ro'
                    )
            finally:
                await conn.close()

            router = router_override or LLMRouter.from_settings(settings)
            descriptions: dict[str, TableDescription] = {}
            try:
                sample_cols = ", ".join(
                    f"{c} ({t})" for c, t in zip(col_names, col_types, strict=True)
                )
                gen = await router.generate_json(
                    "Describe this uploaded CSV table and its columns concisely in plain English.",
                    f"Table: {table_name}\nColumns: {sample_cols}",
                    TableDescriptionLLM,
                )
                descriptions[table_name] = TableDescription(
                    description=gen.data.table_description,
                    columns=gen.data.columns,
                )
            except Exception as exc:
                logger.warning("csv_description_llm_skipped", error=str(exc))

            if router.embed_provider is not None:
                await build_catalog(
                    db,
                    datasource_id=datasource_id,
                    schema_name=schema_name,
                    embed_provider=router.embed_provider,
                    descriptions=descriptions,
                )

            ds = (
                await db.execute(select(Datasource).where(Datasource.id == datasource_id))
            ).scalar_one()
            ds.status = "ready"
            ds.error = None
            await db.commit()
        except Exception as exc:
            logger.error("csv_load_failed", datasource_id=str(datasource_id), error=str(exc))
            ds_err = (
                await db.execute(select(Datasource).where(Datasource.id == datasource_id))
            ).scalar_one_or_none()
            if ds_err is not None:
                ds_err.status = "failed"
                ds_err.error = str(exc)[:300]
                await db.commit()

    if db_override is not None:
        await _run(db_override)
    else:
        async with AppSessionLocal() as session:
            await _run(session)


async def delete_csv_datasource(
    db: AsyncSession, *, datasource_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    """Delete a user-owned CSV datasource and drop its isolated schema."""
    ds = (
        await db.execute(
            select(Datasource).where(Datasource.id == datasource_id, Datasource.owner_id == user_id)
        )
    ).scalar_one_or_none()
    if ds is None:
        raise AppError("Datasource not found.", code="NOT_FOUND", status_code=404)
    if ds.kind != "csv":
        raise AppError("Built-in datasources cannot be deleted.", code="FORBIDDEN", status_code=403)

    schema_name = sanitize_identifier(ds.schema_name)
    await db.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
    await db.delete(ds)
    await db.commit()
