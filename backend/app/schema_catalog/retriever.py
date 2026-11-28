import uuid
from collections import deque
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models import CatalogEntry, TableRelationship
from app.llm.base import LLMProvider

logger = get_logger(__name__)


@dataclass(frozen=True)
class RetrievedSchema:
    tables: list[str]
    schema_text: str
    retrieval_mode: Literal["hybrid", "fts_only", "all"]


def _shortest_path(
    adj: dict[str, set[str]], start: str, goal: str, max_hops: int = 2
) -> list[str] | None:
    if start == goal:
        return [start]
    queue: deque[list[str]] = deque([[start]])
    visited = {start}
    while queue:
        path = queue.popleft()
        if len(path) - 1 >= max_hops:
            continue
        for nxt in sorted(adj.get(path[-1], ())):
            if nxt == goal:
                return [*path, nxt]
            if nxt not in visited:
                visited.add(nxt)
                queue.append([*path, nxt])
    return None


def _render_schema_text(
    selected_tables: list[str],
    table_entries: dict[str, CatalogEntry],
    col_entries: dict[str, list[CatalogEntry]],
    relationships: list[TableRelationship],
) -> str:
    selected_set = set(selected_tables)
    fk_targets: dict[tuple[str, str], str] = {}
    join_lines: list[str] = []
    for rel in relationships:
        fk_targets[(rel.from_table, rel.from_column)] = f"{rel.to_table}.{rel.to_column}"
        if rel.from_table in selected_set and rel.to_table in selected_set:
            join_lines.append(
                f"{rel.from_table}.{rel.from_column} = {rel.to_table}.{rel.to_column}"
            )

    blocks: list[str] = []
    for tname in selected_tables:
        tentry = table_entries.get(tname)
        if tentry is None:
            continue
        desc = tentry.description or ""
        rows_str = f" ({tentry.row_count:,} rows)" if tentry.row_count is not None else ""
        header = f"{tname} — {desc}{rows_str}" if desc else f"{tname}{rows_str}"
        lines = [header]
        for col in col_entries.get(tname, []):
            cname = col.column_name or ""
            dtype = col.data_type or "text"
            fk = fk_targets.get((tname, cname))
            line = f"  {cname} {dtype}"
            if fk:
                line += f" → {fk}"
            if col.sample_values:
                vals = ", ".join(str(v) for v in col.sample_values)
                line += f"  values: {vals}"
            if col.description:
                line += f" — {col.description}"
            lines.append(line)
        blocks.append("\n".join(lines))

    if join_lines:
        unique_joins = list(dict.fromkeys(join_lines))
        blocks.append("Joins:\n" + "\n".join(f"  {j}" for j in unique_joins))

    return "\n\n".join(blocks)


async def retrieve_schema(
    db: AsyncSession,
    *,
    datasource_id: uuid.UUID,
    datasource_kind: str,
    question: str,
    previous_question: str | None = None,
    previous_tables: list[str] | None = None,
    embed_provider: LLMProvider | None = None,
    top_k: int = 5,
    max_tables: int = 7,
) -> RetrievedSchema:
    """Retrieve relevant tables via hybrid vector+FTS RRF + FK expansion and format for prompt."""
    all_entries = (
        (
            await db.execute(
                select(CatalogEntry)
                .where(CatalogEntry.datasource_id == datasource_id)
                .order_by(CatalogEntry.table_name, CatalogEntry.id)
            )
        )
        .scalars()
        .all()
    )

    table_entries: dict[str, CatalogEntry] = {}
    col_entries: dict[str, list[CatalogEntry]] = {}
    for entry in all_entries:
        if entry.column_name is None:
            table_entries[entry.table_name] = entry
        else:
            col_entries.setdefault(entry.table_name, []).append(entry)

    relationships = list(
        (
            await db.execute(
                select(TableRelationship).where(TableRelationship.datasource_id == datasource_id)
            )
        )
        .scalars()
        .all()
    )

    if datasource_kind == "csv" and len(table_entries) <= 3:
        selected = sorted(table_entries.keys())
        return RetrievedSchema(
            tables=selected,
            schema_text=_render_schema_text(selected, table_entries, col_entries, relationships),
            retrieval_mode="all",
        )

    query_text = f"{previous_question} {question}".strip() if previous_question else question

    # Full-text search top 8
    ts_query = func.plainto_tsquery("english", query_text)
    fts_rows = (
        (
            await db.execute(
                select(CatalogEntry.table_name)
                .where(
                    CatalogEntry.datasource_id == datasource_id,
                    CatalogEntry.column_name.is_(None),
                    CatalogEntry.search_tsv.op("@@")(ts_query),
                )
                .order_by(func.ts_rank(CatalogEntry.search_tsv, ts_query).desc())
                .limit(8)
            )
        )
        .scalars()
        .all()
    )

    # Vector search top 8
    vec_rows: list[str] = []
    retrieval_mode: Literal["hybrid", "fts_only", "all"] = "hybrid"
    if embed_provider is not None:
        try:
            vectors = await embed_provider.embed([query_text], task="query")
            query_vec = vectors[0]
            vec_rows = list(
                (
                    await db.execute(
                        select(CatalogEntry.table_name)
                        .where(
                            CatalogEntry.datasource_id == datasource_id,
                            CatalogEntry.column_name.is_(None),
                            CatalogEntry.embedding.is_not(None),
                        )
                        .order_by(CatalogEntry.embedding.cosine_distance(query_vec))
                        .limit(8)
                    )
                )
                .scalars()
                .all()
            )
        except Exception as exc:
            logger.warning(
                "schema_retrieval_embed_failed", error=str(exc), retrieval_mode="fts_only"
            )
            retrieval_mode = "fts_only"
    else:
        retrieval_mode = "fts_only"

    # Reciprocal Rank Fusion (k=60)
    rrf_scores: dict[str, float] = {}
    for rank, tname in enumerate(fts_rows, start=1):
        rrf_scores[tname] = rrf_scores.get(tname, 0.0) + 1.0 / (60 + rank)
    for rank, tname in enumerate(vec_rows, start=1):
        rrf_scores[tname] = rrf_scores.get(tname, 0.0) + 1.0 / (60 + rank)

    ranked = [t for t, _ in sorted(rrf_scores.items(), key=lambda kv: (-kv[1], kv[0]))]
    selected_list: list[str] = ranked[:top_k]

    # Always include previous-turn tables for follow-ups
    for pt in previous_tables or []:
        if pt in table_entries and pt not in selected_list:
            selected_list.append(pt)

    # Fallback if neither FTS nor vector matched anything
    if not selected_list:
        selected_list = sorted(table_entries.keys())[:top_k]

    # FK expansion (shortest path <= 2 hops, cap max_tables)
    adj: dict[str, set[str]] = {}
    for rel in relationships:
        adj.setdefault(rel.from_table, set()).add(rel.to_table)
        adj.setdefault(rel.to_table, set()).add(rel.from_table)

    seeds = list(selected_list)
    for i in range(len(seeds)):
        for j in range(i + 1, len(seeds)):
            if len(selected_list) >= max_tables:
                break
            path = _shortest_path(adj, seeds[i], seeds[j], max_hops=2)
            if path:
                for node in path:
                    if node not in selected_list and len(selected_list) < max_tables:
                        selected_list.append(node)

    schema_text = _render_schema_text(selected_list, table_entries, col_entries, relationships)
    return RetrievedSchema(
        tables=selected_list,
        schema_text=schema_text,
        retrieval_mode=retrieval_mode,
    )
