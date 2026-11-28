from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings


def create_app_engine() -> AsyncEngine:
    """Create the async SQLAlchemy engine for the app schema."""
    settings = get_settings()
    return create_async_engine(settings.app_database_url, pool_pre_ping=True)


app_engine: AsyncEngine = create_app_engine()
AppSessionLocal = async_sessionmaker(app_engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding an async app DB session."""
    async with AppSessionLocal() as session:
        yield session
