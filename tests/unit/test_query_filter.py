from pgcoach.core.target_db import _is_interesting_query


def test_keeps_selects():
    assert _is_interesting_query("SELECT 1") is True
    assert _is_interesting_query("WITH x AS (SELECT 1) SELECT * FROM x") is True


def test_drops_meta():
    assert _is_interesting_query("SHOW search_path") is False
    assert _is_interesting_query("SET enable_seqscan = off") is False
    assert _is_interesting_query("BEGIN") is False
    assert _is_interesting_query("EXPLAIN SELECT 1") is False
    assert _is_interesting_query("SELECT pg_relation_size('foo')") is False
    assert _is_interesting_query("SELECT hypopg_reset()") is False


def test_drops_empty():
    assert _is_interesting_query("") is False
    assert _is_interesting_query("   ") is False
