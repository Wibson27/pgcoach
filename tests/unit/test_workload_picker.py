import random

from pgcoach.workload.queries import TEMPLATES, pick


def test_pick_returns_select_text():
    random.seed(42)
    for _ in range(50):
        sql = pick()
        assert sql.strip().upper().startswith("SELECT")


def test_all_templates_have_positive_weight():
    assert all(t.weight > 0 for t in TEMPLATES)
