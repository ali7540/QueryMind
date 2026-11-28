import time
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.llm.router import LLMRouter
from app.pipeline.chart import ChartHint, ChartSpec, select_chart
from app.pipeline.context import TurnContext, format_history_xml
from app.schema_catalog.retriever import retrieve_schema
from app.sql.executor import execute_sql, record_rejected_audit
from app.sql.serialize import JsonScalar
from app.sql.validator import SQLRejected, ValidatedSQL, validate_sql

logger = get_logger(__name__)

_REPAIRABLE_REJECTION_CODES = frozenset({"PARSE_ERROR", "TABLE_NOT_ALLOWED"})


class SQLGeneration(BaseModel):
    sql: str | None = None
    explanation: str = ""
    assumptions: list[str] = Field(default_factory=list)
    chart: ChartHint = Field(default_factory=ChartHint)
    cannot_answer: bool = False


@dataclass(frozen=True)
class AskResult:
    status: Literal["ok", "error"]
    question: str
    sql: str | None
    explanation: str | None
    assumptions: list[str]
    columns: list[dict[str, str]]
    rows: list[list[JsonScalar]]
    row_count: int
    truncated: bool
    chart_spec: ChartSpec
    error_code: str | None
    error_message: str | None
    provider: str
    model: str
    attempts: int
    latency_ms: int
    tables_used: list[str]
    prompt_version: str
    retrieval_mode: str


@lru_cache(maxsize=8)
def _load_prompt(name: str) -> str:
    path = Path(__file__).resolve().parent / "prompts" / name
    return path.read_text(encoding="utf-8")


def _build_generation_user_prompt(schema_text: str, history_xml: str, question: str) -> str:
    parts = [f"<schema>\n{schema_text}\n</schema>"]
    if history_xml:
        parts.append(history_xml)
    parts.append(f"<question>\n{question}\n</question>")
    return "\n\n".join(parts)


def _build_repair_user_prompt(
    schema_text: str, question: str, failed_sql: str, error_msg: str
) -> str:
    return (
        f"<schema>\n{schema_text}\n</schema>\n\n"
        f"<question>\n{question}\n</question>\n\n"
        f"<failed_sql>\n{failed_sql}\n</failed_sql>\n\n"
        f"<error>\n{error_msg}\n</error>"
    )


class AskPipeline:
    """Orchestrates schema retrieval -> SQL generation -> validation -> execution -> chart."""

    def __init__(self, router: LLMRouter, settings: Settings | None = None) -> None:
        self.router = router
        self.settings = settings or get_settings()

    async def run(
        self,
        db: AsyncSession,
        *,
        question: str,
        datasource_id: uuid.UUID,
        datasource_kind: str,
        schema_name: str,
        user_id: uuid.UUID | None,
        allowed_tables: set[str] | None = None,
        history: list[TurnContext] | None = None,
        previous_tables: list[str] | None = None,
        source: Literal["llm", "eval"] = "llm",
        max_rows: int | None = None,
    ) -> AskResult:
        t0 = time.perf_counter()
        row_cap = max_rows or self.settings.max_rows
        prompt_version = self.settings.prompt_version
        gen_system = _load_prompt(f"sql_generation_{prompt_version}.md")
        repair_system = _load_prompt(f"sql_repair_{prompt_version}.md")

        prev_q = history[-1].question if history else None
        retrieved = await retrieve_schema(
            db,
            datasource_id=datasource_id,
            datasource_kind=datasource_kind,
            question=question,
            previous_question=prev_q,
            previous_tables=previous_tables,
            embed_provider=self.router.embed_provider,
            top_k=self.settings.retrieval_top_k,
        )

        history_xml = format_history_xml(history or [])
        user_prompt = _build_generation_user_prompt(retrieved.schema_text, history_xml, question)

        gen_res = await self.router.generate_json(gen_system, user_prompt, SQLGeneration)
        gen = gen_res.data
        provider = gen_res.provider
        model = gen_res.model
        attempts = 1

        if gen.cannot_answer or not gen.sql:
            latency_ms = int((time.perf_counter() - t0) * 1000)
            return AskResult(
                status="error",
                question=question,
                sql=None,
                explanation=gen.explanation or None,
                assumptions=gen.assumptions,
                columns=[],
                rows=[],
                row_count=0,
                truncated=False,
                chart_spec=ChartSpec(type="table"),
                error_code="CANNOT_ANSWER",
                error_message=gen.explanation or "This question cannot be answered from the data.",
                provider=provider,
                model=model,
                attempts=attempts,
                latency_ms=latency_ms,
                tables_used=retrieved.tables,
                prompt_version=prompt_version,
                retrieval_mode=retrieved.retrieval_mode,
            )

        current_sql = gen.sql
        validated: ValidatedSQL | None = None

        while True:
            try:
                validated = validate_sql(
                    current_sql,
                    allowed_schema=schema_name,
                    allowed_tables=allowed_tables,
                    max_rows=row_cap,
                )
            except SQLRejected as rej:
                await record_rejected_audit(
                    db,
                    user_id=user_id,
                    datasource_id=datasource_id,
                    source=source,
                    sql_original=current_sql,
                    reason_code=rej.reason,
                )
                if attempts == 1 and rej.reason in _REPAIRABLE_REJECTION_CODES:
                    attempts = 2
                    repair_prompt = _build_repair_user_prompt(
                        retrieved.schema_text, question, current_sql, f"{rej.reason}: {rej.message}"
                    )
                    rep_res = await self.router.generate_json(
                        repair_system, repair_prompt, SQLGeneration
                    )
                    gen = rep_res.data
                    provider = rep_res.provider
                    model = rep_res.model
                    if gen.cannot_answer or not gen.sql:
                        return self._error_result(
                            question=question,
                            sql=None,
                            explanation=gen.explanation or None,
                            assumptions=gen.assumptions,
                            error_code="CANNOT_ANSWER",
                            error_message=gen.explanation or "Cannot answer.",
                            provider=provider,
                            model=model,
                            attempts=attempts,
                            t0=t0,
                            tables_used=retrieved.tables,
                            prompt_version=prompt_version,
                            retrieval_mode=retrieved.retrieval_mode,
                        )
                    current_sql = gen.sql
                    continue

                return self._error_result(
                    question=question,
                    sql=current_sql,
                    explanation=gen.explanation or None,
                    assumptions=gen.assumptions,
                    error_code="SQL_REJECTED",
                    error_message=rej.message,
                    provider=provider,
                    model=model,
                    attempts=attempts,
                    t0=t0,
                    tables_used=retrieved.tables,
                    prompt_version=prompt_version,
                    retrieval_mode=retrieved.retrieval_mode,
                )

            try:
                exec_res = await execute_sql(
                    validated,
                    schema_name=schema_name,
                    max_rows=row_cap,
                    timeout_ms=self.settings.query_timeout_ms,
                    app_db=db,
                    user_id=user_id,
                    datasource_id=datasource_id,
                    source=source,
                    sql_original=current_sql,
                )
                break
            except AppError as err:
                if err.code == "QUERY_TIMEOUT" or attempts >= 2:
                    return self._error_result(
                        question=question,
                        sql=validated.sql,
                        explanation=gen.explanation or None,
                        assumptions=gen.assumptions,
                        error_code=err.code,
                        error_message=err.message,
                        provider=provider,
                        model=model,
                        attempts=attempts,
                        t0=t0,
                        tables_used=list(validated.tables),
                        prompt_version=prompt_version,
                        retrieval_mode=retrieved.retrieval_mode,
                    )
                attempts = 2
                db_err = str(err.details.get("db_error") or err.message)
                repair_prompt = _build_repair_user_prompt(
                    retrieved.schema_text, question, validated.sql, db_err
                )
                rep_res = await self.router.generate_json(
                    repair_system, repair_prompt, SQLGeneration
                )
                gen = rep_res.data
                provider = rep_res.provider
                model = rep_res.model
                if gen.cannot_answer or not gen.sql:
                    return self._error_result(
                        question=question,
                        sql=None,
                        explanation=gen.explanation or None,
                        assumptions=gen.assumptions,
                        error_code="CANNOT_ANSWER",
                        error_message=gen.explanation or "Cannot answer.",
                        provider=provider,
                        model=model,
                        attempts=attempts,
                        t0=t0,
                        tables_used=retrieved.tables,
                        prompt_version=prompt_version,
                        retrieval_mode=retrieved.retrieval_mode,
                    )
                current_sql = gen.sql

        chart_spec = select_chart(exec_res.columns, exec_res.rows, gen.chart)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        logger.info(
            "ask_pipeline_completed",
            provider=provider,
            model=model,
            attempts=attempts,
            tables_used=list(validated.tables),
            retrieval_mode=retrieved.retrieval_mode,
            row_count=exec_res.row_count,
            latency_ms=latency_ms,
        )
        return AskResult(
            status="ok",
            question=question,
            sql=validated.sql,
            explanation=gen.explanation,
            assumptions=gen.assumptions,
            columns=exec_res.columns,
            rows=exec_res.rows,
            row_count=exec_res.row_count,
            truncated=exec_res.truncated,
            chart_spec=chart_spec,
            error_code=None,
            error_message=None,
            provider=provider,
            model=model,
            attempts=attempts,
            latency_ms=latency_ms,
            tables_used=list(validated.tables),
            prompt_version=prompt_version,
            retrieval_mode=retrieved.retrieval_mode,
        )

    @staticmethod
    def _error_result(
        *,
        question: str,
        sql: str | None,
        explanation: str | None,
        assumptions: list[str],
        error_code: str,
        error_message: str,
        provider: str,
        model: str,
        attempts: int,
        t0: float,
        tables_used: list[str],
        prompt_version: str,
        retrieval_mode: str,
    ) -> AskResult:
        return AskResult(
            status="error",
            question=question,
            sql=sql,
            explanation=explanation,
            assumptions=assumptions,
            columns=[],
            rows=[],
            row_count=0,
            truncated=False,
            chart_spec=ChartSpec(type="table"),
            error_code=error_code,
            error_message=error_message,
            provider=provider,
            model=model,
            attempts=attempts,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            tables_used=tables_used,
            prompt_version=prompt_version,
            retrieval_mode=retrieval_mode,
        )
