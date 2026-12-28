"""The published scorecard and CI must agree at each guard limit."""

import pytest

from scripts.generate_benchmark_report import evaluate_regressions, guard_results


@pytest.mark.fast
@pytest.mark.parametrize(
    "values, expected",
    [
        ((850, 70_000, 1600, 100), "PASS"),
        ((1200, 50_000, 1200, 160), "WARN"),
        ((1201, 49_999, 1199, 161), "FAIL"),
    ],
)
def test_report_and_gate_agree(values, expected):
    launch, stream, store, tree = values
    data = {
        "imports": {"full_app_ms": launch},
        "streaming": [{"lines": 500_000, "rate": stream}],
        "graphstore": {"scales": [{"count": 10_000, "batch_rate": store}]},
        "browser": [{"entities": 10_000, "build_ms": tree}],
    }
    assert [row[-1] for row in guard_results(data)] == [expected] * 4
    warnings, failures = evaluate_regressions(data)
    assert len(warnings) == (4 if expected == "WARN" else 0)
    assert len(failures) == (4 if expected == "FAIL" else 0)
