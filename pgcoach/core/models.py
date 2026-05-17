"""SQLAlchemy ORM models for pgcoach's own database.

Design notes:
  - All times are TIMESTAMPTZ (UTC).
  - `query_id` here mirrors Postgres's `pg_stat_statements.queryid` (bigint).
  - Compound indexes are chosen for the dashboard's actual access patterns:
    "latest observations for a query", "active regressions", "pending recs".
"""

from datetime import datetime
from enum import Enum

from sqlalchemy import (
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class RecommendationStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class RegressionKind(str, Enum):
    COST_SPIKE = "cost_spike"
    PLAN_SHAPE_CHANGE = "plan_shape_change"
    NEW_SEQ_SCAN = "new_seq_scan"


class RecommendationKind(str, Enum):
    MISSING_INDEX = "missing_index"
    QUERY_REWRITE = "query_rewrite"


class MonitoredDatabase(Base):
    """Represents a database that pgcoach watches.

    v1 only has a single entry (the seeded target-db), but the schema is
    multi-tenant ready.
    """

    __tablename__ = "monitored_databases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    dsn: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class QueryObservation(Base):
    """A single snapshot row from pg_stat_statements.

    Cumulative counters are converted to deltas at read time (or we just
    store snapshots and let the dashboard diff). v1: store snapshots.
    """

    __tablename__ = "query_observations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    database_id: Mapped[int] = mapped_column(ForeignKey("monitored_databases.id"))
    queryid: Mapped[int] = mapped_column(BigInteger, index=True)
    query_text: Mapped[str] = mapped_column(Text)
    calls: Mapped[int] = mapped_column(BigInteger)
    total_exec_ms: Mapped[float] = mapped_column(Float)
    mean_exec_ms: Mapped[float] = mapped_column(Float)
    rows: Mapped[int] = mapped_column(BigInteger)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        Index("ix_query_observations_db_queryid_time", "database_id", "queryid", "observed_at"),
    )


class PlanSnapshot(Base):
    """A captured EXPLAIN plan for a queryid at a point in time."""

    __tablename__ = "plan_snapshots"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    database_id: Mapped[int] = mapped_column(ForeignKey("monitored_databases.id"))
    queryid: Mapped[int] = mapped_column(BigInteger, index=True)
    plan: Mapped[dict] = mapped_column(JSONB)
    total_cost: Mapped[float] = mapped_column(Float)
    has_seq_scan: Mapped[bool] = mapped_column(default=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        Index("ix_plan_snapshots_db_queryid_time", "database_id", "queryid", "captured_at"),
    )


class Regression(Base):
    __tablename__ = "regressions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    database_id: Mapped[int] = mapped_column(ForeignKey("monitored_databases.id"))
    queryid: Mapped[int] = mapped_column(BigInteger, index=True)
    kind: Mapped[str] = mapped_column(String(32))
    baseline_plan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("plan_snapshots.id"))
    current_plan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("plan_snapshots.id"))
    severity: Mapped[float] = mapped_column(Float)  # 0..1, higher = worse
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    database_id: Mapped[int] = mapped_column(ForeignKey("monitored_databases.id"))
    queryid: Mapped[int] = mapped_column(BigInteger, index=True)
    plan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("plan_snapshots.id"))
    kind: Mapped[str] = mapped_column(String(32))
    proposal: Mapped[dict] = mapped_column(JSONB)
    hypothetical_plan: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    projected_improvement_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    writeup_md: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=RecommendationStatus.PENDING.value)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_recommendations_status_created", "status", "created_at"),
    )

    plan: Mapped[PlanSnapshot] = relationship(lazy="joined")
