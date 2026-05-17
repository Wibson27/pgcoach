"""Plan regression detection.

A regression is something that got measurably worse for a query.
We detect three kinds for v1:

  cost_spike         current Total Cost is >= 2x the rolling baseline median
  plan_shape_change  root Node Type or join order differs from baseline
  new_seq_scan       baseline had no Seq Scan; current does

Severity is a 0..1 score so the dashboard can rank.
"""

from dataclasses import dataclass
from statistics import median


@dataclass(frozen=True)
class RegressionFinding:
    kind: str
    severity: float
    note: str


SPIKE_FACTOR = 2.0


def _plan_shape(node: dict) -> tuple:
    """A hashable signature of (node type, ordered children signatures)."""
    children = node.get("Plans", [])
    return (node.get("Node Type"), tuple(_plan_shape(c) for c in children))


def detect(
    baseline_plans: list[dict],
    baseline_costs: list[float],
    baseline_has_seq_scans: list[bool],
    current_plan: dict,
    current_cost: float,
    current_has_seq_scan: bool,
) -> list[RegressionFinding]:
    """Compare current observation against the historical baseline list.

    `baseline_plans` etc. are the most recent N (e.g. last 10) observations,
    NOT including `current_*`. If baseline is empty (first observation),
    nothing can be a regression.
    """
    findings: list[RegressionFinding] = []
    if not baseline_plans:
        return findings

    # cost spike
    baseline_median = median(baseline_costs)
    if baseline_median > 0 and current_cost >= SPIKE_FACTOR * baseline_median:
        ratio = current_cost / baseline_median
        severity = min(1.0, (ratio - 1.0) / 4.0)  # 2x => 0.25, 5x => 1.0
        findings.append(
            RegressionFinding(
                kind="cost_spike",
                severity=severity,
                note=f"cost {current_cost:.0f} vs baseline median {baseline_median:.0f}",
            )
        )

    # plan shape change vs the *most recent* baseline plan
    baseline_shape = _plan_shape(baseline_plans[-1].get("Plan", {}))
    current_shape = _plan_shape(current_plan.get("Plan", {}))
    if baseline_shape != current_shape:
        findings.append(
            RegressionFinding(
                kind="plan_shape_change",
                severity=0.6,
                note="plan tree structure changed since previous observation",
            )
        )

    # new seq scan
    if current_has_seq_scan and not any(baseline_has_seq_scans):
        findings.append(
            RegressionFinding(
                kind="new_seq_scan",
                severity=0.8,
                note="query started using a sequential scan",
            )
        )

    return findings
