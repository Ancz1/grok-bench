"""Tests for mock/live-like runner, Markdown/HTML reporting, and regression diffing."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from grok_bench.cli import main as cli_main
from grok_bench.diff import compare_runs
from grok_bench.report import render_html, render_markdown
from grok_bench.runner import estimate_cost_usd, load_suite_file, run_suite


class TestRunnerReportAndDiff(unittest.TestCase):
    def setUp(self) -> None:
        self.suite_path = Path(__file__).resolve().parent.parent / "suites" / "grok_agent_eval.json"
        self.suite = load_suite_file(self.suite_path)

    def test_grok_47_pricing_and_suite_override(self) -> None:
        self.assertAlmostEqual(estimate_cost_usd("grok-4.7", 500_000, 250_000), 2.5)
        custom_suite = json.loads(json.dumps(self.suite))
        custom_suite["pricing_overrides"] = {"grok-4.7": [4.00, 12.00]}
        run = run_suite(custom_suite, model="grok-4.7", mock=True)
        base_run = run_suite(self.suite, model="grok-4.7", mock=True)
        self.assertEqual(run["summary"]["passed"], 4)
        self.assertAlmostEqual(
            run["summary"]["estimated_cost_usd"],
            base_run["summary"]["estimated_cost_usd"] * 2.0,
            places=5,
        )

    def test_gpt_63_astra_pricing_and_init_command(self) -> None:
        self.assertAlmostEqual(estimate_cost_usd("gpt-6.3-astra", 500_000, 250_000), 14.0)
        g47 = run_suite(self.suite, model="grok-4.7", mock=True)
        astra = run_suite(self.suite, model="gpt-6.3-astra", mock=True)
        self.assertGreater(
            astra["summary"]["estimated_cost_usd"],
            g47["summary"]["estimated_cost_usd"] * 4.0,
        )

        with tempfile.TemporaryDirectory() as tmp:
            suite_file = Path(tmp) / "starter.json"
            self.assertEqual(cli_main(["init", str(suite_file), "--name", "smoke-starter"]), 0)
            loaded = load_suite_file(suite_file)
            self.assertEqual(loaded["name"], "smoke-starter")
            starter_run = run_suite(loaded, model="gpt-6.3-astra", mock=True)
            self.assertEqual(starter_run["summary"]["passed"], starter_run["summary"]["total"])

    def test_mock_suite_passes_all_cases(self) -> None:
        run = run_suite(self.suite, model="grok-3-mini", mock=True)
        self.assertEqual(run["summary"]["total"], 4)
        self.assertEqual(run["summary"]["passed"], 4)
        self.assertEqual(run["summary"]["failed"], 0)
        self.assertGreater(run["summary"]["estimated_cost_usd"], 0)

    def test_markdown_and_html_reports_render_cleanly(self) -> None:
        run = run_suite(self.suite, model="grok-4", mock=True)
        md = render_markdown(run)
        self.assertIn("grok-agent-core-v1", md)
        self.assertIn("4/4 (100.0%)", md)

        html_doc = render_html(run)
        self.assertIn("<!doctype html>", html_doc)
        self.assertIn("lookup_shipment", html_doc)

    def test_diff_detects_regressions_and_cli_exits_nonzero(self) -> None:
        baseline = run_suite(self.suite, model="grok-4", mock=True)
        degraded = json.loads(json.dumps(baseline))
        degraded["results"][1]["passed"] = False
        degraded["summary"]["passed"] = 3
        degraded["summary"]["failed"] = 1
        degraded["summary"]["pass_rate"] = 0.75

        delta = compare_runs(baseline, degraded)
        self.assertEqual(delta["regressions"], ["tool-call-order-lookup"])
        self.assertEqual(delta["improvements"], [])
        self.assertAlmostEqual(delta["pass_rate_delta"], -0.25)

        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "base.json"
            p2 = Path(tmp) / "cand.json"
            p1.write_text(json.dumps(baseline), encoding="utf-8")
            p2.write_text(json.dumps(degraded), encoding="utf-8")
            code = cli_main(["diff", str(p1), str(p2), "--fail-on-regression"])
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
