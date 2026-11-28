from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings


def create_app_engine() -> AsyncEngine:
    """Create the async SQLAlchemy engine for the app_rw role."""
    settings = get_settings()
    return create_async_engine(settings.app_database_url, pool_pre_ping=True)


def create_analyst_engine() -> AsyncEngine:
    """Create the async SQLAlchemy engine for the read-only analyst_ro role."""
    settings = get_settings()
    return create_async_engine(settings.analyst_database_url, pool_pre_ping=True)


app_engine: AsyncEngine = create_app_engine()
analyst_engine: AsyncEngine = create_analyst_engine()
AppSessionLocal = async_sessionmaker(app_engine, expire_on_commit=False, class_=AsyncSession)
