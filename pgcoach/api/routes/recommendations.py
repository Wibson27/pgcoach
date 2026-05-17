from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from pgcoach.api.deps import get_event_bus, get_session, require_token
from pgcoach.core.events import EventBus
from pgcoach.core.models import Recommendation, RecommendationStatus
from pgcoach.core.schemas import DecisionRequest, RecommendationOut

router = APIRouter(
    prefix="/api/recommendations", tags=["recommendations"], dependencies=[Depends(require_token)]
)


@router.get("", response_model=list[RecommendationOut])
async def list_recommendations(
    status: str | None = Query(default=None, pattern="^(pending|accepted|rejected)$"),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> list[RecommendationOut]:
    stmt = select(Recommendation)
    if status:
        stmt = stmt.where(Recommendation.status == status)
    stmt = stmt.order_by(desc(Recommendation.created_at)).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return [RecommendationOut.model_validate(r) for r in rows]


@router.get("/{rec_id}", response_model=RecommendationOut)
async def get_recommendation(
    rec_id: int,
    session: AsyncSession = Depends(get_session),
) -> RecommendationOut:
    rec = await session.get(Recommendation, rec_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="recommendation not found")
    return RecommendationOut.model_validate(rec)


async def _decide(
    rec_id: int,
    new_status: RecommendationStatus,
    session: AsyncSession,
    bus: EventBus,
) -> RecommendationOut:
    rec = await session.get(Recommendation, rec_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="recommendation not found")
    if rec.status != RecommendationStatus.PENDING.value:
        raise HTTPException(status_code=409, detail=f"already {rec.status}")
    rec.status = new_status.value
    rec.decided_at = datetime.now(timezone.utc)
    await session.flush()
    await bus.publish(
        "recommendation_decided", {"id": rec.id, "status": rec.status}
    )
    return RecommendationOut.model_validate(rec)


@router.post("/{rec_id}/accept", response_model=RecommendationOut)
async def accept(
    rec_id: int,
    _body: DecisionRequest | None = None,
    session: AsyncSession = Depends(get_session),
    bus: EventBus = Depends(get_event_bus),
) -> RecommendationOut:
    return await _decide(rec_id, RecommendationStatus.ACCEPTED, session, bus)


@router.post("/{rec_id}/reject", response_model=RecommendationOut)
async def reject(
    rec_id: int,
    _body: DecisionRequest | None = None,
    session: AsyncSession = Depends(get_session),
    bus: EventBus = Depends(get_event_bus),
) -> RecommendationOut:
    return await _decide(rec_id, RecommendationStatus.REJECTED, session, bus)
