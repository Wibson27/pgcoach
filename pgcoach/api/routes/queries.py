"""Query list and detail endpoints.

The list endpoint returns the most recent observation per queryid (using a
window function — server-side, single round-trip). The detail endpoint
returns plan history for the chart.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from pgcoach.api.deps import get_session, require_token
from pgcoach.core.models import PlanSnapshot, QueryObservation
from pgcoach.core.schemas import PlanSnapshotOut, QueryDetail, QueryListItem

router = APIRouter(prefix="/api/queries", tags=["queries"], dependencies=[Depends(require_token)])


@router.get("", response_model=list[QueryListItem])
async def list_queries(
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> list[QueryListItem]:
    # One row per queryid: the latest observation + the latest plan summary.
    sql = text(
        """
        WITH latest_obs AS (
            SELECT DISTINCT ON (queryid)
                queryid, query_text, calls, total_exec_ms, mean_exec_ms, rows, observed_at
            FROM query_observations
            ORDER BY queryid, observed_at DESC
        ),
        latest_plan AS (
            SELECT DISTINCT ON (queryid)
                queryid, total_cost, has_seq_scan
            FROM plan_snapshots
            ORDER BY queryid, captured_at DESC
        )
        SELECT
            o.queryid, o.query_text, o.calls, o.total_exec_ms, o.mean_exec_ms, o.rows,
            COALESCE(p.has_seq_scan, false) AS has_seq_scan,
            p.total_cost AS latest_total_cost,
            o.observed_at
        FROM latest_obs o
        LEFT JOIN latest_plan p USING (queryid)
        ORDER BY o.total_exec_ms DESC
        LIMIT :limit
        """
    )
    result = await session.execute(sql, {"limit": limit})
    return [QueryListItem.model_validate(row._mapping) for row in result.all()]


@router.get("/{queryid}", response_model=QueryDetail)
async def get_query(
    queryid: int,
    session: AsyncSession = Depends(get_session),
) -> QueryDetail:
    latest_obs = (
        await session.execute(
            select(QueryObservation)
            .where(QueryObservation.queryid == queryid)
            .order_by(desc(QueryObservation.observed_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest_obs is None:
        raise HTTPException(status_code=404, detail="query not found")

    plans = (
        await session.execute(
            select(PlanSnapshot)
            .where(PlanSnapshot.queryid == queryid)
            .order_by(desc(PlanSnapshot.captured_at))
            .limit(50)
        )
    ).scalars().all()

    return QueryDetail(
        queryid=queryid,
        query_text=latest_obs.query_text,
        plans=[PlanSnapshotOut.model_validate(p) for p in plans],
    )
