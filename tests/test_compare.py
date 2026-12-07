"""Tests for multi-model side-by-side comparison Markdown/HTML rendering and CLI."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from grok_bench.cli import main as cli_main
from grok_bench.compare import build_comparison_matrix, render_comparison_html, render_comparison_markdown
from grok_bench.runner import load_suite_file, run_suite


class TestMultiModelComparison(unittest.TestCase):
    def setUp(self) -> None:
        suite_path = Path(__file__).resolve().parent.parent / "suites" / "grok_agent_eval.json"
        self.suite = load_suite_file(suite_path)
        self.run_grok4 = run_suite(self.suite, model="grok-4", mock=True)
        self.run_fast = run_suite(self.suite, model="grok-4-fast", mock=True)
        self.run_mini = run_suite(self.suite, model="grok-3-mini", mock=True)

    def test_matrix_and_markdown_include_all_models(self) -> None:
        matrix = build_comparison_matrix([self.run_grok4, self.run_fast, self.run_mini])
        self.assertEqual([m["model"] for m in matrix["models"]], ["grok-4", "grok-4-fast", "grok-3-mini"])
        self.assertEqual(len(matrix["cases"]), 4)

        md = render_comparison_markdown([self.run_grok4, self.run_mini])
        self.assertIn("grok-4", md)
        self.assertIn("grok-3-mini", md)
        self.assertIn("tool-call-order-lookup", md)

    def test_html_comparison_and_cli_write_file(self) -> None:
        html_doc = render_comparison_html([self.run_grok4, self.run_fast, self.run_mini])
        self.assertIn("<!doctype html>", html_doc)
        self.assertIn("grok-4-fast", html_doc)
        self.assertIn("Per-Case Assertion Matrix", html_doc)

        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "r1.json"
            p2 = Path(tmp) / "r2.json"
            out = Path(tmp) / "compare.html"
            p1.write_text(json.dumps(self.run_grok4), encoding="utf-8")
            p2.write_text(json.dumps(self.run_mini), encoding="utf-8")
            code = cli_main(["compare", str(p1), str(p2), "--format", "html", "--out", str(out)])
            self.assertEqual(code, 0)
            self.assertTrue(out.exists())
            self.assertIn("grok-3-mini", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
