from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.engines import AppSessionLocal, app_engine

__all__ = ["AppSessionLocal", "app_engine", "get_db"]


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding an async app DB session."""
    async with AppSessionLocal() as session:
        yield session
