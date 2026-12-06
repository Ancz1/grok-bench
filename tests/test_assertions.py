"""Unit tests for assertion evaluators (JSON schema, regex, tool calls, latency)."""

from __future__ import annotations

import unittest

from grok_bench.assertions import evaluate_assertions


class TestAssertions(unittest.TestCase):
    def test_json_schema_passes_fenced_json(self) -> None:
        text = '```json\n{"version": "1.0", "breaking": false, "items": [1, 2]}\n```'
        res = evaluate_assertions(
            [
                {
                    "type": "json_schema",
                    "required": ["version", "breaking", "items"],
                    "properties": {"version": "string", "breaking": "boolean", "items": "array"},
                }
            ],
            output_text=text,
            tool_calls=[],
            latency_ms=100.0,
        )
        self.assertTrue(res[0].passed)

    def test_json_schema_fails_wrong_type(self) -> None:
        res = evaluate_assertions(
            [{"type": "json_schema", "required": ["count"], "properties": {"count": "integer"}}],
            output_text='{"count": "three"}',
            tool_calls=[],
            latency_ms=50.0,
        )
        self.assertFalse(res[0].passed)
        self.assertIn("expected integer", res[0].detail)

    def test_tool_call_subset_matching(self) -> None:
        calls = [{"name": "lookup_shipment", "arguments": {"order_id": "ORD-1", "region": "US", "verbose": True}}]
        ok_res = evaluate_assertions(
            [{"type": "tool_call", "name": "lookup_shipment", "arguments_subset": {"order_id": "ORD-1"}}],
            output_text="",
            tool_calls=calls,
            latency_ms=120.0,
        )
        self.assertTrue(ok_res[0].passed)

        bad_res = evaluate_assertions(
            [{"type": "tool_call", "name": "lookup_shipment", "arguments_subset": {"region": "EU"}}],
            output_text="",
            tool_calls=calls,
            latency_ms=120.0,
        )
        self.assertFalse(bad_res[0].passed)

    def test_latency_and_regex_assertions(self) -> None:
        res = evaluate_assertions(
            [
                {"type": "regex", "pattern": r"\$20\.00"},
                {"type": "max_latency_ms", "value": 150},
            ],
            output_text="Target selling price is $20.00.",
            tool_calls=[],
            latency_ms=220.0,
        )
        self.assertTrue(res[0].passed)
        self.assertFalse(res[1].passed)


if __name__ == "__main__":
    unittest.main()
