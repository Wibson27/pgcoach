"""LangGraph agent.

Topology:

      START
        |
   gather_context        (target-db: extract tables -> schema info)
        |
     propose             (LLM with_structured_output -> list of CREATE INDEX DDLs)
        |
    validate             (target-db: hypopg create -> EXPLAIN -> diff cost)
        |
      write              (LLM -> markdown writeup)
        |
   persist + publish     (coach-db insert + redis event)
        |
       END

The LLM is bounded: it never executes SQL directly, never sees credentials,
and its proposals are mechanically verified via hypopg before anything is
shown to a human. If hypopg shows zero improvement, the recommendation is
dropped (no noise).
"""

import json
from datetime import datetime, timezone
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select

from pgcoach.agent.prompts import PROPOSER_SYSTEM, WRITEUP_SYSTEM
from pgcoach.agent.state import AgentState, Validation
from pgcoach.agent.tools import ProposedIndexes
from pgcoach.core.config import Settings
from pgcoach.core.db import coach_session
from pgcoach.core.events import EventBus
from pgcoach.core.logging import get_logger
from pgcoach.core.models import PlanSnapshot, Recommendation, RecommendationKind
from pgcoach.core.target_db import (
    TargetDBClient,
    extract_referenced_tables,
    extract_total_cost,
)

log = get_logger(__name__)

MIN_IMPROVEMENT_PCT = 10.0  # below this we don't bother surfacing


def build_agent_graph(settings: Settings, target: TargetDBClient):
    """Compile the LangGraph for query-improvement recommendation.

    The TargetDBClient and LLM are captured by closure so we don't have to
    smuggle non-serializable objects through the agent state dict.
    """

    llm = ChatOpenAI(
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        api_key=settings.openai_api_key,
    )
    proposer_llm = llm.with_structured_output(ProposedIndexes)

    async def gather_context(state: AgentState) -> dict[str, Any]:
        tables = extract_referenced_tables(state["current_plan"])
        schema = await target.get_schema_summary(tables) if tables else {}
        return {"referenced_tables": tables, "schema": schema}

    async def propose(state: AgentState) -> dict[str, Any]:
        prompt = (
            f"Query:\n{state['query_text']}\n\n"
            f"Current EXPLAIN plan (JSON):\n{json.dumps(state['current_plan'])[:6000]}\n\n"
            f"Referenced tables and their schema:\n{json.dumps(state['schema'])[:6000]}"
        )
        result = await proposer_llm.ainvoke(
            [SystemMessage(content=PROPOSER_SYSTEM), HumanMessage(content=prompt)]
        )
        proposals = [p.model_dump() for p in result.proposals]
        return {"proposals": proposals}

    async def validate(state: AgentState) -> dict[str, Any]:
        baseline_cost = state["current_cost"]
        validations: list[Validation] = []

        for proposal in state.get("proposals", []):
            try:
                hypo_plan = await target.explain_with_hypothetical_index(
                    state["query_text"], proposal["ddl"]
                )
            except Exception as exc:
                log.warning("hypopg_failed", ddl=proposal["ddl"], error=str(exc))
                continue

            new_cost = extract_total_cost(hypo_plan)
            improvement = (
                (baseline_cost - new_cost) / baseline_cost * 100.0
                if baseline_cost > 0
                else 0.0
            )
            validations.append(
                Validation(
                    proposal=proposal,
                    original_cost=baseline_cost,
                    new_cost=new_cost,
                    improvement_pct=improvement,
                    hypothetical_plan=hypo_plan,
                )
            )

        validations.sort(key=lambda v: v["improvement_pct"], reverse=True)
        best = (
            validations[0]
            if validations and validations[0]["improvement_pct"] >= MIN_IMPROVEMENT_PCT
            else None
        )
        return {"validations": validations, "best": best}

    async def write(state: AgentState) -> dict[str, Any]:
        best = state.get("best")
        if best is None:
            return {"writeup_md": ""}

        context_md = (
            f"Query:\n```sql\n{state['query_text']}\n```\n\n"
            f"Winning index: `{best['proposal']['ddl']}`\n"
            f"Rationale: {best['proposal']['rationale']}\n"
            f"Cost before: {best['original_cost']:.0f}\n"
            f"Cost after (hypothetical): {best['new_cost']:.0f}\n"
            f"Improvement: {best['improvement_pct']:.1f}%"
        )
        response = await llm.ainvoke(
            [SystemMessage(content=WRITEUP_SYSTEM), HumanMessage(content=context_md)]
        )
        return {"writeup_md": response.content}

    builder = StateGraph(AgentState)
    builder.add_node("gather_context", gather_context)
    builder.add_node("propose", propose)
    builder.add_node("validate", validate)
    builder.add_node("write", write)
    builder.add_edge(START, "gather_context")
    builder.add_edge("gather_context", "propose")
    builder.add_edge("propose", "validate")
    builder.add_edge("validate", "write")
    builder.add_edge("write", END)
    return builder.compile()


async def run_agent_for(
    settings: Settings,
    bus: EventBus,
    agent_graph,
    queryid: int,
    query_text: str,
    plan_id: int,
) -> None:
    """End-to-end: load the plan, run the agent, persist a Recommendation, publish."""

    async with coach_session(settings) as session:
        plan_row = (
            await session.execute(select(PlanSnapshot).where(PlanSnapshot.id == plan_id))
        ).scalar_one()
        initial_state: AgentState = {
            "queryid": queryid,
            "query_text": query_text,
            "plan_id": plan_id,
            "current_plan": plan_row.plan,
            "current_cost": plan_row.total_cost,
        }

    log.info("agent_running", queryid=queryid)
    final: AgentState = await agent_graph.ainvoke(initial_state)

    best = final.get("best")
    if best is None or not final.get("writeup_md"):
        log.info("agent_no_recommendation", queryid=queryid)
        return

    async with coach_session(settings) as session:
        plan_row = (
            await session.execute(select(PlanSnapshot).where(PlanSnapshot.id == plan_id))
        ).scalar_one()
        rec = Recommendation(
            database_id=plan_row.database_id,
            queryid=queryid,
            plan_id=plan_id,
            kind=RecommendationKind.MISSING_INDEX.value,
            proposal=best["proposal"],
            hypothetical_plan=best["hypothetical_plan"],
            projected_improvement_pct=best["improvement_pct"],
            writeup_md=final["writeup_md"],
        )
        session.add(rec)
        await session.flush()
        await bus.publish(
            "recommendation",
            {
                "id": rec.id,
                "queryid": queryid,
                "improvement_pct": best["improvement_pct"],
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        log.info("agent_recommendation_created", queryid=queryid, rec_id=rec.id)
