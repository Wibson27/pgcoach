"""Pydantic DTOs for the API surface.

ORM models live in models.py; these are the wire shapes.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class QueryListItem(BaseModel):
    """One row in the dashboard's query list — the most recent snapshot per query."""

    model_config = ConfigDict(from_attributes=True)

    queryid: int
    query_text: str
    calls: int
    total_exec_ms: float
    mean_exec_ms: float
    rows: int
    has_seq_scan: bool
    latest_total_cost: float | None
    observed_at: datetime


class PlanSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    total_cost: float
    has_seq_scan: bool
    captured_at: datetime
    plan: dict[str, Any]


class QueryDetail(BaseModel):
    queryid: int
    query_text: str
    plans: list[PlanSnapshotOut]


class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    queryid: int
    kind: str
    proposal: dict[str, Any]
    hypothetical_plan: dict[str, Any] | None
    projected_improvement_pct: float | None
    writeup_md: str
    status: str
    created_at: datetime
    decided_at: datetime | None


class DecisionRequest(BaseModel):
    note: str | None = None


class ScanResponse(BaseModel):
    triggered: bool
    message: str


class HealthResponse(BaseModel):
    status: str
    coach_db: bool
    target_db: bool
    redis: bool
