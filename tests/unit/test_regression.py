from pgcoach.worker.regression import detect


def _plan(node_type: str, cost: float, children: list[dict] | None = None) -> dict:
    return {"Plan": {"Node Type": node_type, "Total Cost": cost, "Plans": children or []}}


def test_empty_baseline_means_no_findings():
    findings = detect(
        baseline_plans=[],
        baseline_costs=[],
        baseline_has_seq_scans=[],
        current_plan=_plan("Seq Scan", 1000.0),
        current_cost=1000.0,
        current_has_seq_scan=True,
    )
    assert findings == []


def test_cost_spike_detected():
    baseline = [_plan("Index Scan", 100.0) for _ in range(5)]
    findings = detect(
        baseline_plans=baseline,
        baseline_costs=[100.0] * 5,
        baseline_has_seq_scans=[False] * 5,
        current_plan=_plan("Index Scan", 500.0),
        current_cost=500.0,
        current_has_seq_scan=False,
    )
    kinds = {f.kind for f in findings}
    assert "cost_spike" in kinds


def test_new_seq_scan_detected():
    baseline = [_plan("Index Scan", 100.0) for _ in range(3)]
    findings = detect(
        baseline_plans=baseline,
        baseline_costs=[100.0] * 3,
        baseline_has_seq_scans=[False] * 3,
        current_plan=_plan("Seq Scan", 250.0),
        current_cost=250.0,
        current_has_seq_scan=True,
    )
    kinds = {f.kind for f in findings}
    assert "new_seq_scan" in kinds
    assert "plan_shape_change" in kinds  # shape changed too


def test_plan_shape_change_only():
    baseline = [_plan("Index Scan", 100.0) for _ in range(3)]
    findings = detect(
        baseline_plans=baseline,
        baseline_costs=[100.0] * 3,
        baseline_has_seq_scans=[False] * 3,
        current_plan=_plan("Bitmap Heap Scan", 110.0),
        current_cost=110.0,
        current_has_seq_scan=False,
    )
    kinds = {f.kind for f in findings}
    assert "plan_shape_change" in kinds
    assert "cost_spike" not in kinds
