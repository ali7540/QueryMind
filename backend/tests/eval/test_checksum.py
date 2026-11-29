from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.eval.checksum import compute_db_checksum


async def test_db_checksum_stable_and_detects_mutation(db_session: AsyncSession) -> None:
    await db_session.execute(text("CREATE SCHEMA IF NOT EXISTS olist"))
    await db_session.execute(text("CREATE TABLE IF NOT EXISTS olist.items (id int)"))
    await db_session.execute(text("INSERT INTO olist.items VALUES (1)"))
    await db_session.commit()

    c1 = await compute_db_checksum(db_session)
    c2 = await compute_db_checksum(db_session)
    assert c1 == c2

    db_session.add(User(email="mut@example.com", name="Mut", role="user"))
    await db_session.commit()
    c3 = await compute_db_checksum(db_session)
    assert c1 != c3
