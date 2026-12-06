"""Compare two grok-bench runs to surface regressions and improvements in CI."""

from __future__ import annotations

from typing import Any


def compare_runs(baseline: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    base_map = {r["case_id"]: r for r in baseline.get("results", [])}
    cand_map = {r["case_id"]: r for r in candidate.get("results", [])}

    regressions: list[str] = []
    improvements: list[str] = []
    unchanged_pass = 0
    unchanged_fail = 0

    for cid in sorted(set(base_map) | set(cand_map)):
        b = base_map.get(cid)
        c = cand_map.get(cid)
        if b and c:
            if b["passed"] and not c["passed"]:
                regressions.append(cid)
            elif not b["passed"] and c["passed"]:
                improvements.append(cid)
            elif c["passed"]:
                unchanged_pass += 1
            else:
                unchanged_fail += 1
        elif c and not c["passed"]:
            regressions.append(cid)

    base_s = baseline["summary"]
    cand_s = candidate["summary"]
    return {
        "baseline_model": baseline.get("model"),
        "candidate_model": candidate.get("model"),
        "pass_rate_delta": round(cand_s["pass_rate"] - base_s["pass_rate"], 4),
        "avg_latency_delta_ms": round(cand_s["avg_latency_ms"] - base_s["avg_latency_ms"], 2),
        "cost_delta_usd": round(cand_s["estimated_cost_usd"] - base_s["estimated_cost_usd"], 6),
        "regressions": regressions,
        "improvements": improvements,
        "unchanged_pass": unchanged_pass,
        "unchanged_fail": unchanged_fail,
    }
