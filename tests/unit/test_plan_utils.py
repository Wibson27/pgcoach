"""Pure-function tests for plan parsing helpers. No DB required."""

from pgcoach.core.target_db import (
    extract_referenced_tables,
    extract_total_cost,
    has_seq_scan,
)


def _wrap(plan: dict) -> dict:
    return {"Plan": plan}


def test_extract_total_cost_basic():
    env = _wrap({"Node Type": "Seq Scan", "Total Cost": 1234.5})
    assert extract_total_cost(env) == 1234.5


def test_extract_total_cost_missing_defaults_to_zero():
    assert extract_total_cost({"Plan": {}}) == 0.0
    assert extract_total_cost({}) == 0.0


def test_has_seq_scan_top_level():
    env = _wrap({"Node Type": "Seq Scan", "Total Cost": 100.0})
    assert has_seq_scan(env) is True


def test_has_seq_scan_nested():
    env = _wrap(
        {
            "Node Type": "Hash Join",
            "Total Cost": 500.0,
            "Plans": [
                {"Node Type": "Index Scan", "Total Cost": 100.0},
                {
                    "Node Type": "Hash",
                    "Plans": [{"Node Type": "Seq Scan", "Total Cost": 400.0}],
                },
            ],
        }
    )
    assert has_seq_scan(env) is True


def test_has_seq_scan_absent():
    env = _wrap(
        {
            "Node Type": "Nested Loop",
            "Plans": [
                {"Node Type": "Index Scan"},
                {"Node Type": "Index Only Scan"},
            ],
        }
    )
    assert has_seq_scan(env) is False


def test_extract_referenced_tables_dedups_and_sorts():
    env = _wrap(
        {
            "Node Type": "Nested Loop",
            "Plans": [
                {"Node Type": "Seq Scan", "Relation Name": "events"},
                {
                    "Node Type": "Hash",
                    "Plans": [
                        {"Node Type": "Seq Scan", "Relation Name": "users"},
                        {"Node Type": "Index Scan", "Relation Name": "events"},
                    ],
                },
            ],
        }
    )
    assert extract_referenced_tables(env) == ["events", "users"]
