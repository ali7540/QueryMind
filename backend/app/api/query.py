import csv
import io
import time
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.conversations import get_llm_router
from app.api.schemas import (
    AnswerMessageOut,
    AnswerMeta,
    ColumnMeta,
    QueryDownloadRequest,
    QueryExplainRequest,
    QueryExplainResponse,
    QueryRunRequest,
)
from app.auth.deps import current_user
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.datasources.service import get_allowed_tables, get_datasource_for_user
from app.db.models import Conversation, Message, User
from app.db.session import get_db
from app.llm.router import LLMRouter
from app.pipeline.chart import select_chart
from app.pipeline.explain import explain_sql
from app.sql.executor import execute_sql, record_rejected_audit
from app.sql.validator import SQLRejected, validate_sql

router = APIRouter(prefix="/query", tags=["query"])


@router.post("/run", response_model=AnswerMessageOut)
@limiter.limit("20/minute;300/day")
async def run_sql_query(
    request: Request,
    body: QueryRunRequest,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnswerMessageOut:
    settings = get_settings()
    ds = await get_datasource_for_user(db, body.datasource_id, user.id)
    allowed_tables = await get_allowed_tables(db, ds.id)
    t0 = time.perf_counter()

    try:
        validated = validate_sql(
            body.sql,
            allowed_schema=ds.schema_name,
            allowed_tables=allowed_tables,
            max_rows=settings.max_rows,
        )
    except SQLRejected as rej:
        await record_rejected_audit(
            db,
            user_id=user.id,
            datasource_id=ds.id,
            source="user",
            sql_original=body.sql,
            reason_code=rej.reason,
        )
        raise

    exec_res = await execute_sql(
        validated,
        schema_name=ds.schema_name,
        max_rows=settings.max_rows,
        timeout_ms=settings.query_timeout_ms,
        app_db=db,
        user_id=user.id,
        datasource_id=ds.id,
        source="user",
        sql_original=body.sql,
    )
    chart_spec = select_chart(exec_res.columns, exec_res.rows, None)
    latency_ms = int((time.perf_counter() - t0) * 1000)

    msg_id = None
    created_at = datetime.now(UTC)

    if body.conversation_id is not None:
        conv = (
            await db.execute(
                select(Conversation).where(
                    Conversation.id == body.conversation_id,
                    Conversation.user_id == user.id,
                )
            )
        ).scalar_one_or_none()
        if conv is None:
            raise AppError("Conversation not found.", code="NOT_FOUND", status_code=404)

        user_msg = Message(
            conversation_id=conv.id,
            role="user",
            content="Edited SQL query",
        )
        db.add(user_msg)
        await db.flush()

        assistant_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content="",
            status="ok",
            sql=validated.sql,
            explanation=None,
            assumptions=[],
            chart_spec=chart_spec.model_dump(),
            result_preview={
                "columns": exec_res.columns,
                "rows": exec_res.rows[:50],
                "truncated": exec_res.truncated or exec_res.row_count > 50,
            },
            row_count=exec_res.row_count,
            provider="user",
            model="manual",
            attempts=1,
            latency_ms=latency_ms,
            tables_used=list(validated.tables),
            prompt_version=settings.prompt_version,
        )
        db.add(assistant_msg)
        conv.updated_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(assistant_msg)
        msg_id = assistant_msg.id
        created_at = assistant_msg.created_at

    import uuid as uuid_mod

    return AnswerMessageOut(
        id=msg_id or uuid_mod.uuid4(),
        created_at=created_at,
        status="ok",
        question="Edited SQL query",
        sql=validated.sql,
        explanation=None,
        assumptions=[],
        columns=[ColumnMeta(name=c["name"], type=c["type"]) for c in exec_res.columns],
        rows=exec_res.rows,
        row_count=exec_res.row_count,
        truncated=exec_res.truncated,
        chart_spec=chart_spec,
        error=None,
        meta=AnswerMeta(
            provider="user",
            model="manual",
            attempts=1,
            latency_ms=latency_ms,
            tables_used=list(validated.tables),
            prompt_version=settings.prompt_version,
        ),
    )


@router.post("/explain", response_model=QueryExplainResponse)
async def explain_sql_query(
    body: QueryExplainRequest,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    llm_router: Annotated[LLMRouter, Depends(get_llm_router)],
) -> QueryExplainResponse:
    ds = await get_datasource_for_user(db, body.datasource_id, user.id)
    allowed_tables = await get_allowed_tables(db, ds.id)
    try:
        explanation = await explain_sql(
            body.sql,
            schema_name=ds.schema_name,
            allowed_tables=allowed_tables,
            router=llm_router,
        )
    except SQLRejected as rej:
        await record_rejected_audit(
            db,
            user_id=user.id,
            datasource_id=ds.id,
            source="user",
            sql_original=body.sql,
            reason_code=rej.reason,
        )
        raise
    return QueryExplainResponse(explanation=explanation)


@router.post("/download")
async def download_sql_csv(
    body: QueryDownloadRequest,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    settings = get_settings()
    ds = await get_datasource_for_user(db, body.datasource_id, user.id)
    allowed_tables = await get_allowed_tables(db, ds.id)

    try:
        validated = validate_sql(
            body.sql,
            allowed_schema=ds.schema_name,
            allowed_tables=allowed_tables,
            max_rows=settings.download_max_rows,
        )
    except SQLRejected as rej:
        await record_rejected_audit(
            db,
            user_id=user.id,
            datasource_id=ds.id,
            source="user",
            sql_original=body.sql,
            reason_code=rej.reason,
        )
        raise

    exec_res = await execute_sql(
        validated,
        schema_name=ds.schema_name,
        max_rows=settings.download_max_rows,
        timeout_ms=settings.query_timeout_ms,
        app_db=db,
        user_id=user.id,
        datasource_id=ds.id,
        source="user",
        sql_original=body.sql,
    )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([c["name"] for c in exec_res.columns])
    for row in exec_res.rows:
        writer.writerow(["" if v is None else v for v in row])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="querymind-results.csv"'},
    )
