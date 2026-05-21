"""Client for the target Postgres being monitored.

Responsibilities:
  - Poll `pg_stat_statements`
  - Capture `EXPLAIN (GENERIC_PLAN, FORMAT JSON)` plans for normalized queries
  - Drive `hypopg` to validate hypothetical indexes
  - Read schema metadata (tables, columns, existing indexes, row estimates)

Why GENERIC_PLAN: pg_stat_statements stores queries with $1, $2 placeholders.
Plain EXPLAIN refuses these without supplied params. GENERIC_PLAN (PG 16+)
asks the planner to produce a plan it would use when no parameter values are
known yet — exactly what we want for structural cost analysis without
executing the query.

We never use ANALYZE on the target. Plan cost is a proxy; actual execution
is the customer's job to authorize.
"""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row

from pgcoach.core.config import Settings


# Queries we never want to recommend on: pg_catalog noise, our own EXPLAINs,
# hypopg machinery, and the workload-generator's own SELECTs against system tables.
_QUERY_BLOCKLIST_PREFIXES = (
    "EXPLAIN",
    "SET ",
    "SHOW ",
    "BEGIN",
    "COMMIT",
    "ROLLBACK",
    "DEALLOCATE",
    "RESET ",
    "DISCARD",
    "SELECT PG_",
    "SELECT HYPOPG",
    "SELECT CURRENT_",
    "SELECT VERSION",
)


def _is_interesting_query(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    upper = stripped.upper()
    if any(upper.startswith(p) for p in _QUERY_BLOCKLIST_PREFIXES):
        return False
    return upper.startswith("SELECT") or upper.startswith("WITH")


class TargetDBClient:
    """Synchronous psycopg client wrapped in an executor.

    EXPLAIN + hypopg flows need session affinity (hypothetical indexes are
    session-local). Async drivers complicate this. We keep one short-lived
    connection per high-level operation and offload to a thread.
    """

    def __init__(self, settings: Settings) -> None:
        self._dsn = settings.target_dsn_raw

    # ---- connection helpers ----

    @asynccontextmanager
    async def _conn(self) -> AsyncIterator[psycopg.Connection]:
        loop = asyncio.get_running_loop()
        conn = await loop.run_in_executor(None, lambda: psycopg.connect(self._dsn))
        try:
            yield conn
        finally:
            await loop.run_in_executor(None, conn.close)

    async def _run(self, fn, *args):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, fn, *args)

    # ---- pg_stat_statements ----

    async def poll_pg_stat_statements(self, top_k: int, min_mean_ms: float) -> list[dict]:
        """Return the top-K queries by total_exec_time, filtered to SELECTs."""
        sql = """
            SELECT
                queryid,
                query,
                calls,
                total_exec_time,
                mean_exec_time,
                rows
            FROM pg_stat_statements
            WHERE mean_exec_time >= %s
            ORDER BY total_exec_time DESC
            LIMIT %s
        """

        def _fetch(conn: psycopg.Connection) -> list[dict]:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(sql, (min_mean_ms, top_k * 4))  # over-fetch, we filter below
                rows = cur.fetchall()
            return [r for r in rows if _is_interesting_query(r["query"])][:top_k]

        async with self._conn() as conn:
            return await self._run(_fetch, conn)

    async def reset_pg_stat_statements(self) -> None:
        """Mostly useful in tests. Not called in normal operation."""
        async with self._conn() as conn:
            await self._run(lambda c: c.execute("SELECT pg_stat_statements_reset()"), conn)
            await self._run(conn.commit)

    # ---- EXPLAIN ----

    async def explain(self, query_text: str) -> dict[str, Any]:
        """Run EXPLAIN (GENERIC_PLAN, FORMAT JSON) and return the raw plan dict.

        Returns the first element of the JSON array (the plan envelope), which
        contains at minimum:
            { "Plan": { "Node Type": ..., "Total Cost": ..., ... }, ... }
        """
        sql = f"EXPLAIN (GENERIC_PLAN, FORMAT JSON) {query_text}"

        def _explain(conn: psycopg.Connection) -> dict:
            with conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
            return _coerce_explain_row(row)

        async with self._conn() as conn:
            return await self._run(_explain, conn)

    # ---- hypopg validation ----

    async def explain_with_hypothetical_index(
        self,
        query_text: str,
        index_ddl: str,
    ) -> dict[str, Any]:
        """Create a hypothetical index, EXPLAIN the query, then reset.

        The hypothetical index lives only in this session. We always reset
        at the end to avoid leaking into subsequent operations.
        """

        def _do(conn: psycopg.Connection) -> dict:
            with conn.cursor() as cur:
                cur.execute("SELECT hypopg_reset()")
                cur.execute("SELECT hypopg_create_index(%s)", (index_ddl,))
                cur.execute(f"EXPLAIN (GENERIC_PLAN, FORMAT JSON) {query_text}")
                row = cur.fetchone()
                cur.execute("SELECT hypopg_reset()")
            return _coerce_explain_row(row)

        async with self._conn() as conn:
            return await self._run(_do, conn)

    # ---- schema introspection ----

    async def get_schema_summary(self, table_names: list[str]) -> dict[str, Any]:
        """Return DDL-ish summary of the given tables: columns, indexes, row estimates."""
        if not table_names:
            return {}

        cols_sql = """
            SELECT table_name, column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = ANY(%s)
            ORDER BY table_name, ordinal_position
        """
        idx_sql = """
            SELECT tablename, indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = 'public' AND tablename = ANY(%s)
        """
        rows_sql = """
            SELECT relname AS table_name, reltuples::bigint AS row_estimate
            FROM pg_class
            WHERE relkind = 'r' AND relname = ANY(%s)
        """

        def _fetch(conn: psycopg.Connection) -> dict:
            result: dict[str, Any] = {t: {"columns": [], "indexes": [], "rows": None} for t in table_names}
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(cols_sql, (table_names,))
                for r in cur.fetchall():
                    result[r["table_name"]]["columns"].append(
                        {"name": r["column_name"], "type": r["data_type"], "nullable": r["is_nullable"] == "YES"}
                    )
                cur.execute(idx_sql, (table_names,))
                for r in cur.fetchall():
                    result[r["tablename"]]["indexes"].append(
                        {"name": r["indexname"], "ddl": r["indexdef"]}
                    )
                cur.execute(rows_sql, (table_names,))
                for r in cur.fetchall():
                    result[r["table_name"]]["rows"] = int(r["row_estimate"])
            return result

        async with self._conn() as conn:
            return await self._run(_fetch, conn)

    async def list_user_tables(self) -> list[str]:
        sql = """
            SELECT tablename FROM pg_tables
            WHERE schemaname = 'public'
            ORDER BY tablename
        """

        def _fetch(conn: psycopg.Connection) -> list[str]:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [r[0] for r in cur.fetchall()]

        async with self._conn() as conn:
            return await self._run(_fetch, conn)

    async def ping(self) -> bool:
        try:
            async with self._conn() as conn:
                await self._run(lambda c: c.execute("SELECT 1"), conn)
            return True
        except Exception:
            return False


def _coerce_explain_row(row) -> dict:
    """EXPLAIN (FORMAT JSON) returns a single row with one column.

    psycopg usually decodes json automatically into a Python list, but some
    builds return a JSON string. Be defensive.
    """
    payload = row[0]
    if isinstance(payload, str):
        payload = json.loads(payload)
    return payload[0]


def extract_total_cost(plan_envelope: dict) -> float:
    """The top of the EXPLAIN JSON: {"Plan": {"Total Cost": ...}, ...}"""
    return float(plan_envelope.get("Plan", {}).get("Total Cost", 0.0))


def has_seq_scan(plan_envelope: dict) -> bool:
    """Recursively walk plan tree for a Seq Scan node."""

    def _walk(node: dict) -> bool:
        if node.get("Node Type") == "Seq Scan":
            return True
        return any(_walk(child) for child in node.get("Plans", []))

    return _walk(plan_envelope.get("Plan", {}))


def extract_referenced_tables(plan_envelope: dict) -> list[str]:
    """Collect every Relation Name referenced anywhere in the plan tree."""
    seen: set[str] = set()

    def _walk(node: dict) -> None:
        if "Relation Name" in node:
            seen.add(node["Relation Name"])
        for child in node.get("Plans", []):
            _walk(child)

    _walk(plan_envelope.get("Plan", {}))
    return sorted(seen)
