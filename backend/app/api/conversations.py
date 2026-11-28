import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import (
    AnswerError,
    AnswerMessageOut,
    AnswerMeta,
    AskRequest,
    ColumnMeta,
    ConversationOut,
    CreateConversationRequest,
    UpdateConversationRequest,
    UserMessageOut,
)
from app.auth.deps import current_user
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.datasources.service import get_allowed_tables, get_datasource_for_user
from app.db.models import Conversation, Message, User
from app.db.session import get_db
from app.llm.router import LLMRouter
from app.pipeline.ask import AskPipeline
from app.pipeline.chart import ChartSpec
from app.pipeline.context import load_conversation_context

router = APIRouter(prefix="/conversations", tags=["conversations"])

_PREVIEW_MAX_ROWS = 50


def get_llm_router() -> LLMRouter:
    """FastAPI dependency returning the configured LLMRouter."""
    return LLMRouter.from_settings()


async def _get_owned_conversation(
    db: AsyncSession, conversation_id: uuid.UUID, user_id: uuid.UUID
) -> Conversation:
    conv = (
        await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == user_id
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise AppError("Conversation not found.", code="NOT_FOUND", status_code=404)
    return conv


def _message_to_out(msg: Message, prev_question: str) -> UserMessageOut | AnswerMessageOut:
    if msg.role == "user":
        return UserMessageOut(id=msg.id, content=msg.content, created_at=msg.created_at)

    preview = msg.result_preview or {}
    cols = [ColumnMeta.model_validate(c) for c in preview.get("columns", [])]
    rows = preview.get("rows", [])
    truncated = bool(preview.get("truncated", False))
    chart_spec = (
        ChartSpec.model_validate(msg.chart_spec) if msg.chart_spec else ChartSpec(type="table")
    )
    err = (
        AnswerError(code=msg.error_code, message=msg.error_message or "")
        if msg.error_code
        else None
    )
    return AnswerMessageOut(
        id=msg.id,
        created_at=msg.created_at,
        status="ok" if msg.status == "ok" else "error",
        question=prev_question,
        sql=msg.sql,
        explanation=msg.explanation,
        assumptions=list(msg.assumptions or []),
        columns=cols,
        rows=rows,
        row_count=msg.row_count or 0,
        truncated=truncated,
        chart_spec=chart_spec,
        error=err,
        meta=AnswerMeta(
            provider=msg.provider or "unknown",
            model=msg.model or "unknown",
            attempts=msg.attempts or 1,
            latency_ms=msg.latency_ms or 0,
            tables_used=list(msg.tables_used or []),
            prompt_version=msg.prompt_version or "v1",
        ),
    )


@router.get("", response_model=list[ConversationOut])
async def list_conversations(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
) -> list[ConversationOut]:
    stmt = (
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .limit(limit)
    )
    if cursor:
        try:
            cursor_dt = datetime.fromisoformat(cursor)
            stmt = stmt.where(Conversation.updated_at < cursor_dt)
        except ValueError:
            pass
    rows = (await db.execute(stmt)).scalars().all()
    return [
        ConversationOut(
            id=c.id,
            title=c.title,
            datasource_id=c.datasource_id,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in rows
    ]


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    body: CreateConversationRequest,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationOut:
    await get_datasource_for_user(db, body.datasource_id, user.id)
    conv = Conversation(
        user_id=user.id,
        datasource_id=body.datasource_id,
        title=(body.title or "New chat").strip() or "New chat",
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return ConversationOut(
        id=conv.id,
        title=conv.title,
        datasource_id=conv.datasource_id,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[],
    )


@router.get("/{conversation_id}", response_model=ConversationOut)
async def get_conversation(
    conversation_id: uuid.UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationOut:
    conv = await _get_owned_conversation(db, conversation_id, user.id)
    msgs = (
        (
            await db.execute(
                select(Message)
                .where(Message.conversation_id == conv.id)
                .order_by(Message.created_at.asc(), Message.id.asc())
            )
        )
        .scalars()
        .all()
    )

    out_msgs: list[UserMessageOut | AnswerMessageOut] = []
    last_q = ""
    for m in msgs:
        if m.role == "user":
            last_q = m.content
        out_msgs.append(_message_to_out(m, last_q))

    return ConversationOut(
        id=conv.id,
        title=conv.title,
        datasource_id=conv.datasource_id,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=out_msgs,
    )


@router.patch("/{conversation_id}", response_model=ConversationOut)
async def update_conversation(
    conversation_id: uuid.UUID,
    body: UpdateConversationRequest,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationOut:
    conv = await _get_owned_conversation(db, conversation_id, user.id)
    conv.title = body.title.strip()
    conv.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(conv)
    return ConversationOut(
        id=conv.id,
        title=conv.title,
        datasource_id=conv.datasource_id,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    conv = await _get_owned_conversation(db, conversation_id, user.id)
    await db.delete(conv)
    await db.commit()


@router.post("/{conversation_id}/ask", response_model=AnswerMessageOut)
@limiter.limit("20/minute;300/day")
async def ask_question(
    request: Request,
    conversation_id: uuid.UUID,
    body: AskRequest,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    llm_router: Annotated[LLMRouter, Depends(get_llm_router)],
) -> AnswerMessageOut:
    conv = await _get_owned_conversation(db, conversation_id, user.id)
    ds = await get_datasource_for_user(db, conv.datasource_id, user.id)
    allowed_tables = await get_allowed_tables(db, ds.id)
    history, prev_tables = await load_conversation_context(db, conv.id, max_turns=3)

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=body.question.strip(),
    )
    db.add(user_msg)
    await db.flush()

    pipeline = AskPipeline(llm_router)
    result = await pipeline.run(
        db,
        question=body.question.strip(),
        datasource_id=ds.id,
        datasource_kind=ds.kind,
        schema_name=ds.schema_name,
        user_id=user.id,
        allowed_tables=allowed_tables,
        history=history,
        previous_tables=prev_tables,
    )

    preview_rows = result.rows[:_PREVIEW_MAX_ROWS]
    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=result.explanation or result.error_message or "",
        status=result.status,
        sql=result.sql,
        explanation=result.explanation,
        assumptions=result.assumptions,
        chart_spec=result.chart_spec.model_dump(),
        result_preview={
            "columns": result.columns,
            "rows": preview_rows,
            "truncated": result.truncated or result.row_count > _PREVIEW_MAX_ROWS,
        },
        row_count=result.row_count,
        error_code=result.error_code,
        error_message=result.error_message,
        provider=result.provider,
        model=result.model,
        attempts=result.attempts,
        latency_ms=result.latency_ms,
        tables_used=result.tables_used,
        prompt_version=result.prompt_version,
    )
    db.add(assistant_msg)
    if conv.title == "New chat":
        conv.title = body.question.strip()[:80]
    conv.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(assistant_msg)

    return AnswerMessageOut(
        id=assistant_msg.id,
        created_at=assistant_msg.created_at,
        status=result.status,
        question=result.question,
        sql=result.sql,
        explanation=result.explanation,
        assumptions=result.assumptions,
        columns=[ColumnMeta(name=c["name"], type=c["type"]) for c in result.columns],
        rows=result.rows,
        row_count=result.row_count,
        truncated=result.truncated,
        chart_spec=result.chart_spec,
        error=(
            AnswerError(code=result.error_code, message=result.error_message or "")
            if result.error_code
            else None
        ),
        meta=AnswerMeta(
            provider=result.provider,
            model=result.model,
            attempts=result.attempts,
            latency_ms=result.latency_ms,
            tables_used=result.tables_used,
            prompt_version=result.prompt_version,
        ),
    )
