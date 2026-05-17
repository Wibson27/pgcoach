"""Agent state. Kept as a TypedDict so LangGraph's reducer machinery applies.

The target-db client and LLM are NOT in state — they're captured by closure
in build_agent_graph. Keeping state JSON-serializable lets LangGraph add
checkpointing / replay later without changes here.
"""

from typing import Any, TypedDict


class IndexProposal(TypedDict):
    table: str
    columns: list[str]
    ddl: str
    rationale: str


class Validation(TypedDict):
    proposal: IndexProposal
    original_cost: float
    new_cost: float
    improvement_pct: float
    hypothetical_plan: dict[str, Any]


class AgentState(TypedDict, total=False):
    # Input
    queryid: int
    query_text: str
    plan_id: int
    current_plan: dict[str, Any]
    current_cost: float

    # Populated by gather_context
    referenced_tables: list[str]
    schema: dict[str, Any]

    # Populated by propose
    proposals: list[IndexProposal]

    # Populated by validate
    validations: list[Validation]
    best: Validation | None

    # Populated by write
    writeup_md: str
