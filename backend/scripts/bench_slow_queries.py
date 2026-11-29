import asyncio
import time
from pathlib import Path

import yaml
from sqlalchemy import select, text

from app.core.config import get_settings
from app.datasources.service import get_allowed_tables
from app.db.engines import AppSessionLocal, analyst_engine, app_engine
from app.db.models import Datasource, EvalResult
from app.llm.router import LLMRouter
from app.pipeline.ask import AskPipeline
from app.sql.validator import validate_sql


def _pct(vals: list[int], p: float) -> int:
    s = sorted(vals)
    if not s:
        return 0
    return s[min(len(s) - 1, int(round((p / 100.0) * (len(s) - 1))))]


async def run_benchmarks() -> None:
    settings = get_settings()
    root = Path(__file__).resolve().parents[2]
    questions = yaml.safe_load((root / "eval" / "questions.yaml").read_text(encoding="utf-8"))

    async with AppSessionLocal() as db:
        ds = (
            await db.execute(select(Datasource).where(Datasource.schema_name == "olist"))
        ).scalar_one()
        allowed = await get_allowed_tables(db, ds.id)

        # 1. EXPLAIN ANALYZE on 3 slowest eval queries (from latest eval_results or hard queries)
        slow_rows = (
            (
                await db.execute(
                    select(EvalResult)
                    .where(EvalResult.kind == "accuracy", EvalResult.gold_sql.is_not(None))
                    .order_by(EvalResult.latency_ms.desc())
                    .limit(3)
                )
            )
            .scalars()
            .all()
        )

        print("=== EXPLAIN ANALYZE TOP 3 SLOWEST QUERIES ===")
        async with analyst_engine.connect() as conn:
            await conn.execute(text("BEGIN READ ONLY"))
            await conn.execute(text("SET LOCAL search_path = olist"))
            for row in slow_rows:
                v = validate_sql(
                    row.gold_sql or "",
                    allowed_schema="olist",
                    allowed_tables=allowed,
                    max_rows=10000,
                )
                plan = (
                    (await conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS) {v.sql}")))
                    .scalars()
                    .all()
                )
                print(f"\n--- {row.item_id} ({row.latency_ms} ms) ---")
                for line in plan:
                    print(line)
            await conn.execute(text("ROLLBACK"))

        # 2. 20-question real Gemini latency sample
        print("\n=== 20-QUESTION REAL GEMINI LATENCY RUN ===")
        router = LLMRouter.from_settings(settings)
        pipeline = AskPipeline(router, settings)
        latencies: list[int] = []
        min_interval = 60.0 / max(settings.eval_requests_per_minute, 1)

        for q in questions[:20]:
            t0 = time.perf_counter()
            res = await pipeline.run(
                db,
                question=str(q["question"]),
                datasource_id=ds.id,
                datasource_kind=ds.kind,
                schema_name=ds.schema_name,
                user_id=None,
                allowed_tables=allowed,
                source="eval",
                max_rows=500,
            )
            latencies.append(res.latency_ms)
            print(f"[{q['id']}] status={res.status} latency={res.latency_ms}ms")
            elapsed = time.perf_counter() - t0
            if elapsed < min_interval:
                await asyncio.sleep(min_interval - elapsed)

        print(f"\n20-question real p50={_pct(latencies, 50)}ms p95={_pct(latencies, 95)}ms")

    await analyst_engine.dispose()
    await app_engine.dispose()


if __name__ == "__main__":
    asyncio.run(run_benchmarks())
