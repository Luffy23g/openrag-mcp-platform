from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.db.base import Base
from app.db import models  # noqa: F401  (registers the tables on Base)


def check_settings() -> None:
    """Fail early, with a clear message, if the .env is not set up."""
    s = get_settings()
    if not s.database_url:
        raise RuntimeError("OPENRAG_DATABASE_URL is not set in .env")
    if len(s.secret_key) < 32:
        raise RuntimeError("OPENRAG_SECRET_KEY must be set in .env (at least 32 characters)")


@lru_cache
def get_engine() -> AsyncEngine:
    check_settings()
    return create_async_engine(get_settings().database_url, pool_pre_ping=True)


@lru_cache
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        yield session


async def init_db() -> None:
    """Create the tables if they do not exist yet."""
    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    await get_engine().dispose()