"""Assertion evaluators for text, JSON schema, latency, and tool-calling checks."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(slots=True)
class AssertionResult:
    kind: str
    passed: bool
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def extract_json_payload(text: str) -> Any:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 3:
            cleaned = "\n".join(lines[1:-1]).strip()
    return json.loads(cleaned)


def _check_json_type(value: Any, expected_type: str) -> bool:
    mapping = {
        "string": str,
        "number": (int, float),
        "integer": int,
        "boolean": bool,
        "array": list,
        "object": dict,
    }
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    py_type = mapping.get(expected_type)
    if py_type is None:
        return True
    return isinstance(value, py_type)


def evaluate_assertions(
    assertions: list[dict[str, Any]],
    *,
    output_text: str,
    tool_calls: list[dict[str, Any]],
    latency_ms: float,
) -> list[AssertionResult]:
    results: list[AssertionResult] = []
    for spec in assertions:
        kind = str(spec["type"])

        if kind == "contains":
            needle = str(spec["value"])
            case_sensitive = bool(spec.get("case_sensitive", False))
            haystack = output_text if case_sensitive else output_text.lower()
            target = needle if case_sensitive else needle.lower()
            ok = target in haystack
            results.append(
                AssertionResult(
                    kind=kind,
                    passed=ok,
                    detail=f"Expected substring '{needle}'" if not ok else f"Matched '{needle}'",
                )
            )

        elif kind == "not_contains":
            needle = str(spec["value"])
            ok = needle.lower() not in output_text.lower()
            results.append(
                AssertionResult(
                    kind=kind,
                    passed=ok,
                    detail=f"Forbidden substring '{needle}' appeared" if not ok else f"Absent '{needle}'",
                )
            )

        elif kind == "regex":
            pattern = str(spec["pattern"])
            flags = re.IGNORECASE if spec.get("ignore_case", False) else 0
            ok = re.search(pattern, output_text, flags=flags) is not None
            results.append(
                AssertionResult(
                    kind=kind,
                    passed=ok,
                    detail=f"Matched /{pattern}/" if ok else f"Did not match /{pattern}/",
                )
            )

        elif kind == "json_schema":
            try:
                parsed = extract_json_payload(output_text)
            except (json.JSONDecodeError, ValueError) as exc:
                results.append(AssertionResult(kind=kind, passed=False, detail=f"Invalid JSON: {exc}"))
                continue
            if not isinstance(parsed, dict):
                results.append(AssertionResult(kind=kind, passed=False, detail="Expected JSON object"))
                continue
            required = [str(k) for k in spec.get("required", [])]
            missing = [k for k in required if k not in parsed]
            if missing:
                results.append(
                    AssertionResult(kind=kind, passed=False, detail=f"Missing keys: {', '.join(missing)}")
                )
                continue
            type_errors: list[str] = []
            for key, expected_type in dict(spec.get("properties", {})).items():
                if key in parsed and not _check_json_type(parsed[key], str(expected_type)):
                    type_errors.append(f"{key} expected {expected_type}")
            if type_errors:
                results.append(AssertionResult(kind=kind, passed=False, detail="; ".join(type_errors)))
            else:
                results.append(
                    AssertionResult(kind=kind, passed=True, detail=f"Valid JSON with {len(parsed)} keys")
                )

        elif kind == "tool_call":
            expected_name = str(spec["name"])
            expected_args = dict(spec.get("arguments_subset", {}))
            matched = None
            for call in tool_calls:
                if call.get("name") == expected_name:
                    matched = call
                    break
            if not matched:
                actual = [c.get("name") for c in tool_calls]
                results.append(
                    AssertionResult(
                        kind=kind,
                        passed=False,
                        detail=f"Expected tool '{expected_name}', got {actual}",
                    )
                )
                continue
            call_args = matched.get("arguments", {})
            if isinstance(call_args, str):
                try:
                    call_args = json.loads(call_args)
                except json.JSONDecodeError:
                    call_args = {}
            mismatches = [
                f"{k}: expected {v!r}, got {call_args.get(k)!r}"
                for k, v in expected_args.items()
                if call_args.get(k) != v
            ]
            if mismatches:
                results.append(AssertionResult(kind=kind, passed=False, detail="; ".join(mismatches)))
            else:
                results.append(
                    AssertionResult(kind=kind, passed=True, detail=f"Tool '{expected_name}' called with valid args")
                )

        elif kind == "max_latency_ms":
            limit = float(spec["value"])
            ok = latency_ms <= limit
            results.append(
                AssertionResult(
                    kind=kind,
                    passed=ok,
                    detail=f"{latency_ms:.1f}ms <= {limit:.0f}ms" if ok else f"{latency_ms:.1f}ms > {limit:.0f}ms",
                )
            )

        else:
            results.append(AssertionResult(kind=kind, passed=False, detail=f"Unknown assertion type '{kind}'"))

    return results
