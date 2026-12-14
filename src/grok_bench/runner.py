"""Benchmark runner supporting live xAI Grok API and deterministic offline replay."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .assertions import AssertionResult, evaluate_assertions

DEFAULT_XAI_BASE_URL = "https://api.x.ai/v1"

# Indicative USD per 1M tokens (input, output) for cost budgeting; overrideable via suite config.
# Standard tier (<200k prompt tokens for grok-4.7).
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "grok-4.7": (2.00, 6.00),
    "gpt-6.3-astra": (8.00, 40.00),
    "grok-4": (3.00, 15.00),
    "grok-4-fast": (0.20, 0.50),
    "grok-3": (3.00, 15.00),
    "grok-3-mini": (0.30, 0.50),
}


@dataclass(slots=True)
class CaseResult:
    case_id: str
    category: str
    passed: bool
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
    output_text: str
    tool_calls: list[dict[str, Any]]
    assertions: list[dict[str, Any]]
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def estimate_cost_usd(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    pricing_overrides: dict[str, tuple[float, float]] | None = None,
) -> float:
    table = dict(MODEL_PRICING_PER_1M)
    if pricing_overrides:
        table.update(pricing_overrides)
    in_rate, out_rate = table.get(model, (1.00, 3.00))
    cost = (prompt_tokens / 1_000_000.0) * in_rate + (completion_tokens / 1_000_000.0) * out_rate
    return round(cost, 6)


def _call_xai_live(
    *,
    model: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    response_format: dict[str, Any] | None,
    temperature: float,
    api_key: str,
    base_url: str,
    timeout_s: float,
) -> tuple[str, list[dict[str, Any]], int, int, float]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    if response_format:
        payload["response_format"] = response_format

    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url=f"{base_url.rstrip('/')}/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": f"grok-bench/{__version__}",
        },
        method="POST",
    )

    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error: {exc.reason}") from exc
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    msg = raw["choices"][0]["message"]
    content = str(msg.get("content") or "")
    normalized_calls: list[dict[str, Any]] = []
    for tc in msg.get("tool_calls") or []:
        fn = tc.get("function") or {}
        raw_args = fn.get("arguments", "{}")
        try:
            parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        except json.JSONDecodeError:
            parsed_args = {}
        normalized_calls.append({"name": fn.get("name", ""), "arguments": parsed_args})

    usage = raw.get("usage") or {}
    return (
        content,
        normalized_calls,
        int(usage.get("prompt_tokens", 0)),
        int(usage.get("completion_tokens", 0)),
        elapsed_ms,
    )


def _run_mock_case(case: dict[str, Any]) -> tuple[str, list[dict[str, Any]], int, int, float]:
    mock = case.get("mock_response") or {}
    content = str(mock.get("content", ""))
    tool_calls = list(mock.get("tool_calls", []))
    prompt_tokens = int(mock.get("prompt_tokens", max(24, len(str(case.get("prompt", ""))) // 3)))
    completion_tokens = int(mock.get("completion_tokens", max(16, len(content) // 3)))
    latency_ms = float(mock.get("latency_ms", 185.0))
    return content, tool_calls, prompt_tokens, completion_tokens, latency_ms


def run_suite(
    suite: dict[str, Any],
    *,
    model: str = "grok-3-mini",
    mock: bool = False,
    api_key: str | None = None,
    base_url: str | None = None,
    timeout_s: float = 45.0,
) -> dict[str, Any]:
    """Execute every test case in a suite and compute aggregate summary metrics."""
    resolved_key = api_key if api_key is not None else os.environ.get("XAI_API_KEY", "").strip()
    resolved_base = base_url or os.environ.get("XAI_BASE_URL", DEFAULT_XAI_BASE_URL)
    if not mock and not resolved_key:
        raise RuntimeError("XAI_API_KEY is required for live runs (pass --mock for offline replay).")

    default_system = suite.get("system_prompt")
    raw_overrides = suite.get("pricing_overrides")
    pricing_overrides: dict[str, tuple[float, float]] | None = None
    if isinstance(raw_overrides, dict):
        pricing_overrides = {
            str(k): (float(v[0]), float(v[1]))
            for k, v in raw_overrides.items()
            if isinstance(v, (list, tuple)) and len(v) == 2
        }
    cases = list(suite.get("cases", []))
    results: list[CaseResult] = []

    for case in cases:
        case_id = str(case["id"])
        category = str(case.get("category", "general"))
        messages: list[dict[str, Any]] = []
        sys_prompt = case.get("system_prompt", default_system)
        if sys_prompt:
            messages.append({"role": "system", "content": str(sys_prompt)})
        messages.append({"role": "user", "content": str(case["prompt"])})

        try:
            if mock:
                content, tool_calls, in_tok, out_tok, latency_ms = _run_mock_case(case)
            else:
                content, tool_calls, in_tok, out_tok, latency_ms = _call_xai_live(
                    model=model,
                    messages=messages,
                    tools=case.get("tools"),
                    response_format=case.get("response_format"),
                    temperature=float(case.get("temperature", 0.0)),
                    api_key=resolved_key,
                    base_url=resolved_base,
                    timeout_s=timeout_s,
                )
            assertion_results: list[AssertionResult] = evaluate_assertions(
                case.get("assertions", []),
                output_text=content,
                tool_calls=tool_calls,
                latency_ms=latency_ms,
            )
            passed = all(a.passed for a in assertion_results)
            cost = estimate_cost_usd(model, in_tok, out_tok, pricing_overrides=pricing_overrides)
            results.append(
                CaseResult(
                    case_id=case_id,
                    category=category,
                    passed=passed,
                    latency_ms=latency_ms,
                    prompt_tokens=in_tok,
                    completion_tokens=out_tok,
                    estimated_cost_usd=cost,
                    output_text=content,
                    tool_calls=tool_calls,
                    assertions=[a.to_dict() for a in assertion_results],
                )
            )
        except Exception as exc:  # noqa: BLE001
            results.append(
                CaseResult(
                    case_id=case_id,
                    category=category,
                    passed=False,
                    latency_ms=0.0,
                    prompt_tokens=0,
                    completion_tokens=0,
                    estimated_cost_usd=0.0,
                    output_text="",
                    tool_calls=[],
                    assertions=[],
                    error=str(exc),
                )
            )

    total = len(results)
    passed_count = sum(1 for r in results if r.passed)
    latencies = sorted(r.latency_ms for r in results if r.latency_ms > 0)
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
    p95_index = min(len(latencies) - 1, int(len(latencies) * 0.95)) if latencies else 0
    p95_latency = latencies[p95_index] if latencies else 0.0
    total_cost = round(sum(r.estimated_cost_usd for r in results), 6)

    return {
        "suite_name": suite.get("name", "unnamed-suite"),
        "model": model,
        "mode": "mock" if mock else "live",
        "timestamp_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "summary": {
            "total": total,
            "passed": passed_count,
            "failed": total - passed_count,
            "pass_rate": round(passed_count / total, 4) if total else 0.0,
            "avg_latency_ms": avg_latency,
            "p95_latency_ms": p95_latency,
            "total_prompt_tokens": sum(r.prompt_tokens for r in results),
            "total_completion_tokens": sum(r.completion_tokens for r in results),
            "estimated_cost_usd": total_cost,
        },
        "results": [r.to_dict() for r in results],
    }


def load_suite_file(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
