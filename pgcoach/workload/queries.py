"""Realistic query templates fired against target-db.

The mix is intentionally chosen so:
  - several queries trigger Seq Scans (missing indexes) — agent will recommend
  - several are already well-indexed — agent will find no improvement
  - one mutates pg_stat_statements predictably (high call count, low cost)

All values use literals (NOT placeholders) so pg_stat_statements normalizes
them itself — closer to how a real app's traffic shows up.
"""

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Template:
    weight: int  # higher = picked more often
    sql_fn: callable  # type: ignore[type-arg]


def _q_events_by_user() -> str:
    user_id = random.randint(1, 10000)
    return f"SELECT id, event_type, created_at FROM events WHERE user_id = {user_id} ORDER BY created_at DESC LIMIT 25"


def _q_recent_events_by_type() -> str:
    et = random.choice(["login", "page_view", "api_call", "purchase"])
    return (
        f"SELECT user_id, count(*) FROM events "
        f"WHERE event_type = '{et}' AND created_at > now() - interval '7 days' "
        f"GROUP BY user_id ORDER BY count(*) DESC LIMIT 20"
    )


def _q_payments_by_user() -> str:
    user_id = random.randint(1, 10000)
    return f"SELECT id, amount_cents, currency, status, created_at FROM payments WHERE user_id = {user_id}"


def _q_audit_by_actor() -> str:
    actor = random.randint(1, 10000)
    return f"SELECT action, resource_type, created_at FROM audit_log WHERE actor_id = {actor} ORDER BY created_at DESC LIMIT 50"


def _q_user_lookup() -> str:
    # well-indexed (unique on email) — should find no improvement
    user_id = random.randint(1, 10000)
    return f"SELECT id, email, full_name FROM users WHERE email = 'user{user_id}@acme.test'"


def _q_country_summary() -> str:
    # seq scan on users — missing index on country_code
    cc = random.choice(["US", "GB", "DE", "JP", "ID", "IN", "BR"])
    return f"SELECT subscription_tier, count(*) FROM users WHERE country_code = '{cc}' GROUP BY subscription_tier"


def _q_failed_payments() -> str:
    return (
        "SELECT user_id, count(*) FROM payments "
        "WHERE status = 'failed' AND created_at > now() - interval '30 days' "
        "GROUP BY user_id HAVING count(*) > 1 ORDER BY count(*) DESC LIMIT 10"
    )


TEMPLATES: list[Template] = [
    Template(weight=5, sql_fn=_q_events_by_user),
    Template(weight=3, sql_fn=_q_recent_events_by_type),
    Template(weight=4, sql_fn=_q_payments_by_user),
    Template(weight=3, sql_fn=_q_audit_by_actor),
    Template(weight=2, sql_fn=_q_user_lookup),
    Template(weight=2, sql_fn=_q_country_summary),
    Template(weight=2, sql_fn=_q_failed_payments),
]


def pick() -> str:
    total = sum(t.weight for t in TEMPLATES)
    r = random.uniform(0, total)
    acc = 0.0
    for t in TEMPLATES:
        acc += t.weight
        if r <= acc:
            return t.sql_fn()
    return TEMPLATES[-1].sql_fn()
