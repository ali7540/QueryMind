from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Conversation, Datasource, Message, User


async def test_insert_read_and_cascade_delete(db_session: AsyncSession) -> None:
    user = User(email="Alice@Example.com", name="Alice", role="user")
    db_session.add(user)
    await db_session.flush()

    ds = Datasource(
        owner_id=None,
        name="Olist",
        kind="builtin",
        schema_name="olist",
        status="ready",
    )
    db_session.add(ds)
    await db_session.flush()

    conv = Conversation(
        user_id=user.id,
        datasource_id=ds.id,
        title="Revenue check",
    )
    db_session.add(conv)
    await db_session.flush()

    msg = Message(
        conversation_id=conv.id,
        role="user",
        content="What is total revenue?",
    )
    db_session.add(msg)
    await db_session.commit()

    # Case-insensitive citext lookup
    fetched_user = (
        await db_session.execute(select(User).where(User.email == "alice@example.com"))
    ).scalar_one()
    assert fetched_user.id == user.id

    fetched_conv = (
        await db_session.execute(select(Conversation).where(Conversation.id == conv.id))
    ).scalar_one()
    assert fetched_conv.title == "Revenue check"

    fetched_msg = (
        await db_session.execute(select(Message).where(Message.conversation_id == conv.id))
    ).scalar_one()
    assert fetched_msg.content == "What is total revenue?"

    # Cascade delete of user removes their conversations and messages
    await db_session.delete(fetched_user)
    await db_session.commit()

    remaining_convs = (
        (await db_session.execute(select(Conversation).where(Conversation.user_id == user.id)))
        .scalars()
        .all()
    )
    remaining_msgs = (
        (await db_session.execute(select(Message).where(Message.conversation_id == conv.id)))
        .scalars()
        .all()
    )
    assert remaining_convs == []
    assert remaining_msgs == []
