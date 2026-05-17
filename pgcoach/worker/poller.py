"""Poller: snapshot pg_stat_statements, capture plans, persist, detect regressions.

One pass:
  1. Read top-K rows from pg_stat_statements on the target.
  2. For each, write a QueryObservation row.
  3. For each, EXPLAIN (no analyze) and write a PlanSnapshot row.
  4. Pull recent baseline plans for that queryid and run regression detection.
  5. Publish events to Redis so the dashboard updates live.
  6. If agent is enabled and the query is interesting, enqueue it for the agent.
"""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from pgcoach.core.config import Settings
from pgcoach.core.db import coach_session
from pgcoach.core.events import EventBus
from pgcoach.core.logging import get_logger
from pgcoach.core.models import MonitoredDatabase, PlanSnapshot, QueryObservation, Regression
from pgcoach.core.target_db import TargetDBClient, extract_total_cost, has_seq_scan
from pgcoach.worker.regression import detect

log = get_logger(__name__)

BASELINE_WINDOW = 10  # last N plans considered "baseline" for regression detection


async def _ensure_monitored_database(
    session: AsyncSession, name: str, dsn: str
) -> MonitoredDatabase:
    result = await session.execute(
        select(MonitoredDatabase).where(MonitoredDatabase.name == name)
    )
    db = result.scalar_one_or_none()
    if db is None:
        db = MonitoredDatabase(name=name, dsn=dsn)
        session.add(db)
        await session.flush()
    return db


async def _load_baseline(
    session: AsyncSession, database_id: int, queryid: int
) -> list[PlanSnapshot]:
    result = await session.execute(
        select(PlanSnapshot)
        .where(PlanSnapshot.database_id == database_id, PlanSnapshot.queryid == queryid)
        .order_by(PlanSnapshot.captured_at.desc())
        .limit(BASELINE_WINDOW)
    )
    # newest first; reverse so callers see chronological order
    return list(reversed(result.scalars().all()))


async def run_one_pass(
    settings: Settings,
    target: TargetDBClient,
    bus: EventBus,
    agent_queue: asyncio.Queue | None = None,
) -> None:
    snapshots = await target.poll_pg_stat_statements(
        top_k=settings.top_k_queries,
        min_mean_ms=settings.min_mean_exec_ms,
    )
    log.info("polled_pg_stat_statements", count=len(snapshots))

    async with coach_session(settings) as session:
        db = await _ensure_monitored_database(
            session, name="primary", dsn=f"{settings.target_db_host}:{settings.target_db_port}"
        )

        for row in snapshots:
            queryid = int(row["queryid"])
            query_text = row["query"]

            session.add(
                QueryObservation(
                    database_id=db.id,
                    queryid=queryid,
                    query_text=query_text,
                    calls=int(row["calls"]),
                    total_exec_ms=float(row["total_exec_time"]),
                    mean_exec_ms=float(row["mean_exec_time"]),
                    rows=int(row["rows"]),
                )
            )

            try:
                plan = await target.explain(query_text)
            except Exception as exc:
                log.warning("explain_failed", queryid=queryid, error=str(exc))
                continue

            cost = extract_total_cost(plan)
            seq = has_seq_scan(plan)
            snap = PlanSnapshot(
                database_id=db.id,
                queryid=queryid,
                plan=plan,
                total_cost=cost,
                has_seq_scan=seq,
            )
            session.add(snap)
            await session.flush()  # need snap.id

            baseline = await _load_baseline(session, db.id, queryid)
            # exclude the just-inserted snapshot
            baseline = [b for b in baseline if b.id != snap.id]

            findings = detect(
                baseline_plans=[b.plan for b in baseline],
                baseline_costs=[b.total_cost for b in baseline],
                baseline_has_seq_scans=[b.has_seq_scan for b in baseline],
                current_plan=plan,
                current_cost=cost,
                current_has_seq_scan=seq,
            )

            for finding in findings:
                session.add(
                    Regression(
                        database_id=db.id,
                        queryid=queryid,
                        kind=finding.kind,
                        baseline_plan_id=baseline[-1].id if baseline else snap.id,
                        current_plan_id=snap.id,
                        severity=finding.severity,
                    )
                )
                await bus.publish(
                    "regression",
                    {"queryid": queryid, "kind": finding.kind, "severity": finding.severity},
                )
                log.info("regression_detected", queryid=queryid, kind=finding.kind)

            await bus.publish(
                "observation",
                {"queryid": queryid, "total_cost": cost, "has_seq_scan": seq},
            )

            # Send to the agent if it's interesting: seq scan, or first-time we've seen it.
            if agent_queue is not None and (seq or not baseline):
                await agent_queue.put(
                    {"queryid": queryid, "query_text": query_text, "plan_id": snap.id}
                )
