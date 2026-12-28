"""Verify the offline deterministic evaluation harness passes cleanly."""

from __future__ import annotations

from evals.run_evals import run_offline_evals


def test_offline_eval_harness_passes() -> None:
    results = run_offline_evals()
    assert len(results) >= 7
    failures = [r for r in results if not r.passed]
    assert not failures, f"Offline eval failures: {failures}"
