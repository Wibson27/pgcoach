from collections.abc import AsyncIterator

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from pgcoach.core.config import Settings, get_settings
from pgcoach.core.db import get_coach_session_factory
from pgcoach.core.events import EventBus


async def get_session(
    settings: Settings = Depends(get_settings),
) -> AsyncIterator[AsyncSession]:
    factory = get_coach_session_factory(settings)
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def require_token(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    """Single shared bearer token. v1 is intentionally simple."""
    expected = f"Bearer {settings.api_token}"
    if authorization != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token"
        )


_event_bus: EventBus | None = None


def get_event_bus(settings: Settings = Depends(get_settings)) -> EventBus:
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus(settings)
    return _event_bus
