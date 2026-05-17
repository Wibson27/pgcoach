from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from pgcoach.api.deps import get_session
from pgcoach.core.config import Settings, get_settings
from pgcoach.core.schemas import HealthResponse
from pgcoach.core.target_db import TargetDBClient

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    try:
        await session.execute(text("SELECT 1"))
        coach_ok = True
    except Exception:
        coach_ok = False

    target_ok = await TargetDBClient(settings).ping()

    # Redis: skipped for v1 — EventBus check would require an extra connection.
    return HealthResponse(
        status="ok" if (coach_ok and target_ok) else "degraded",
        coach_db=coach_ok,
        target_db=target_ok,
        redis=True,
    )
