from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.engines import analyst_engine, app_engine
from app.db.session import get_db
from app.main import app


def _admin_url_for_postgres() -> str:
    settings = get_settings()
    base = settings.test_database_url.rsplit("/", 1)[0]
    return f"{base}/postgres"


async def _recreate_test_db() -> None:
    admin_engine = create_async_engine(
        _admin_url_for_postgres(), isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    async with admin_engine.connect() as conn:
        await conn.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = 'querymind_test' AND pid <> pg_backend_pid()"
            )
        )
        await conn.execute(text("DROP DATABASE IF EXISTS querymind_test"))
        await conn.execute(text("CREATE DATABASE querymind_test"))
    await admin_engine.dispose()


async def _drop_test_db() -> None:
    admin_engine = create_async_engine(
        _admin_url_for_postgres(), isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    async with admin_engine.connect() as conn:
        await conn.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = 'querymind_test' AND pid <> pg_backend_pid()"
            )
        )
        await conn.execute(text("DROP DATABASE IF EXISTS querymind_test"))
    await admin_engine.dispose()


@pytest.fixture
async def test_engine() -> AsyncIterator[AsyncEngine]:
    """Create a fresh querymind_test database with the app schema for each test."""
    await _recreate_test_db()
    settings = get_settings()
    engine = create_async_engine(settings.test_database_url, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE SCHEMA IF NOT EXISTS app"))
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS citext"))
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pgcrypto"))
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield engine
    finally:
        await analyst_engine.dispose()
        await app_engine.dispose()
        await engine.dispose()
        await _drop_test_db()


@pytest.fixture
async def db_session(test_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Yield an async session bound to querymind_test."""
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False, class_=AsyncSession)
    async with session_factory() as session:
        yield session


@pytest.fixture
async def client(test_engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    """Yield an httpx AsyncClient wired to the test database."""
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False, class_=AsyncSession)

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    limiter.reset()
    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
