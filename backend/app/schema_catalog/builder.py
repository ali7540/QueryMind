import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CatalogEntry
from app.llm.base import LLMProvider

_IDENT_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
_TEXT_TYPES = frozenset({"text", "character varying", "varchar", "char", "character", "citext"})
_MAX_SAMPLE_DISTINCT = 30
_MAX_SAMPLE_VALUES = 10


@dataclass(frozen=True)
class TableDescription:
    description: str
    columns: dict[str, str]


@dataclass(frozen=True)
class CatalogBuildResult:
    table_count: int
    column_count: int


def _validate_ident(name: str) -> str:
    if not _IDENT_RE.match(name):
        raise ValueError(f"Unsafe SQL identifier: {name!r}")
    return f'"{name}"'


def load_descriptions_yaml(path: Path) -> dict[str, TableDescription]:
    """Load table and column business descriptions from a YAML file."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    tables_raw = raw.get("tables", {})
    result: dict[str, TableDescription] = {}
    for table_name, tdata in tables_raw.items():
        cols = {str(k): str(v) for k, v in (tdata.get("columns") or {}).items()}
        result[str(table_name)] = TableDescription(
            description=str(tdata.get("description") or ""),
            columns=cols,
        )
    return result


def format_table_doc_text(
    table_name: str,
    description: str,
    row_count: int,
    columns: list[tuple[str, str, str | None, list[str] | None]],
) -> str:
    """Build the table-level doc_text used for embedding and full-text search."""
    desc_part = f" {description}" if description else ""
    col_parts: list[str] = []
    for col_name, data_type, col_desc, samples in columns:
        meta = data_type
        if samples:
            meta = f"{data_type}, values: {', '.join(samples)}"
        part = f"{col_name} ({meta})"
        if col_desc:
            part = f"{part} — {col_desc}"
        col_parts.append(part)
    return f"Table {table_name}:{desc_part} ({row_count:,} rows). Columns: {'; '.join(col_parts)}"


async def _sample_low_cardinality(
    db: AsyncSession, q_schema: str, q_table: str, q_col: str
) -> list[str] | None:
    distinct_count = await db.scalar(
        text(f"SELECT COUNT(DISTINCT {q_col}) FROM {q_schema}.{q_table} WHERE {q_col} IS NOT NULL")
    )
    if distinct_count is None or distinct_count == 0 or distinct_count > _MAX_SAMPLE_DISTINCT:
        return None
    rows = (
        await db.execute(
            text(
                f"SELECT {q_col}::text FROM {q_schema}.{q_table} "
                f"WHERE {q_col} IS NOT NULL "
                f"GROUP BY {q_col} ORDER BY COUNT(*) DESC, {q_col} ASC LIMIT :lim"
            ),
            {"lim": _MAX_SAMPLE_VALUES},
        )
    ).all()
    return [str(r[0]) for r in rows]


async def build_catalog(
    db: AsyncSession,
    *,
    datasource_id: uuid.UUID,
    schema_name: str,
    embed_provider: LLMProvider,
    descriptions: dict[str, TableDescription] | None = None,
) -> CatalogBuildResult:
    """Introspect a datasource schema, embed table docs, and replace app.catalog_entries."""
    q_schema = _validate_ident(schema_name)
    desc_map = descriptions or {}

    col_rows = (
        await db.execute(
            text(
                """
                SELECT table_name, column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = :schema
                ORDER BY table_name, ordinal_position
                """
            ),
            {"schema": schema_name},
        )
    ).all()

    tables_cols: dict[str, list[tuple[str, str]]] = {}
    for table_name, column_name, data_type in col_rows:
        tables_cols.setdefault(str(table_name), []).append((str(column_name), str(data_type)))

    table_docs: list[str] = []
    entries: list[CatalogEntry] = []
    table_entries: list[CatalogEntry] = []
    column_count = 0

    for table_name, cols in tables_cols.items():
        q_table = _validate_ident(table_name)
        row_count_val = await db.scalar(text(f"SELECT COUNT(*) FROM {q_schema}.{q_table}"))
        row_count = int(row_count_val or 0)

        tdesc = desc_map.get(table_name)
        table_desc = tdesc.description if tdesc else ""
        col_descs = tdesc.columns if tdesc else {}

        enriched_cols: list[tuple[str, str, str | None, list[str] | None]] = []
        for col_name, data_type in cols:
            q_col = _validate_ident(col_name)
            samples: list[str] | None = None
            if data_type.lower() in _TEXT_TYPES:
                samples = await _sample_low_cardinality(db, q_schema, q_table, q_col)
            col_desc = col_descs.get(col_name)
            enriched_cols.append((col_name, data_type, col_desc, samples))

            col_doc = f"{table_name}.{col_name} ({data_type})"
            if col_desc:
                col_doc = f"{col_doc} — {col_desc}"
            if samples:
                col_doc = f"{col_doc} (values: {', '.join(samples)})"

            entries.append(
                CatalogEntry(
                    datasource_id=datasource_id,
                    table_name=table_name,
                    column_name=col_name,
                    data_type=data_type,
                    description=col_desc,
                    sample_values=samples,
                    row_count=None,
                    doc_text=col_doc,
                    embedding=None,
                )
            )
            column_count += 1

        doc_text = format_table_doc_text(table_name, table_desc, row_count, enriched_cols)
        table_docs.append(doc_text)
        table_entries.append(
            CatalogEntry(
                datasource_id=datasource_id,
                table_name=table_name,
                column_name=None,
                data_type=None,
                description=table_desc or None,
                sample_values=None,
                row_count=row_count,
                doc_text=doc_text,
                embedding=None,
            )
        )

    if table_docs:
        vectors = await embed_provider.embed(table_docs, task="document")
        for entry, vec in zip(table_entries, vectors, strict=True):
            entry.embedding = vec

    await db.execute(delete(CatalogEntry).where(CatalogEntry.datasource_id == datasource_id))
    db.add_all(table_entries)
    db.add_all(entries)
    await db.commit()

    return CatalogBuildResult(table_count=len(table_entries), column_count=column_count)


def default_olist_descriptions_path() -> Path:
    return Path(__file__).resolve().parent / "olist_descriptions.yaml"


def parse_sample_values(raw: Any) -> list[str] | None:
    if raw is None:
        return None
    return [str(x) for x in raw]
