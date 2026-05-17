from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from pgcoach.core.config import Settings

_coach_engine: AsyncEngine | None = None
_coach_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_coach_engine(settings: Settings) -> AsyncEngine:
    """Lazily-created singleton engine for pgcoach's own DB."""
    global _coach_engine
    if _coach_engine is None:
        _coach_engine = create_async_engine(
            settings.coach_dsn_async,
            pool_size=10,
            max_overflow=10,
            pool_pre_ping=True,
            pool_recycle=1800,
        )
    return _coach_engine


def get_coach_session_factory(settings: Settings) -> async_sessionmaker[AsyncSession]:
    global _coach_session_factory
    if _coach_session_factory is None:
        _coach_session_factory = async_sessionmaker(
            get_coach_engine(settings), expire_on_commit=False
        )
    return _coach_session_factory


@asynccontextmanager
async def coach_session(settings: Settings) -> AsyncIterator[AsyncSession]:
    factory = get_coach_session_factory(settings)
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def dispose_engines() -> None:
    """For graceful shutdown."""
    global _coach_engine
    if _coach_engine is not None:
        await _coach_engine.dispose()
        _coach_engine = None
