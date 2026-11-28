import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Message


@dataclass(frozen=True)
class TurnContext:
    question: str
    sql: str
    tables_used: list[str]


async def load_conversation_context(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    *,
    max_turns: int = 3,
) -> tuple[list[TurnContext], list[str]]:
    """Load up to the last `max_turns` SQL-bearing turns and most recent tables_used."""
    messages = (
        (
            await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.created_at.asc(), Message.id.asc())
            )
        )
        .scalars()
        .all()
    )

    turns: list[TurnContext] = []
    last_user_question = ""
    for msg in messages:
        if msg.role == "user":
            last_user_question = msg.content
        elif msg.role == "assistant" and msg.sql:
            turns.append(
                TurnContext(
                    question=last_user_question,
                    sql=msg.sql,
                    tables_used=list(msg.tables_used or []),
                )
            )

    recent_turns = turns[-max_turns:]
    previous_tables = recent_turns[-1].tables_used if recent_turns else []
    return recent_turns, previous_tables


def format_history_xml(turns: list[TurnContext]) -> str:
    """Format previous turns as a <history> block for the SQL generation prompt."""
    if not turns:
        return ""
    lines = ["<history>"]
    for idx, turn in enumerate(turns, start=1):
        lines.append(f"Turn {idx} question: {turn.question}")
        lines.append(f"Turn {idx} SQL: {turn.sql}")
    lines.append("</history>")
    return "\n".join(lines)
