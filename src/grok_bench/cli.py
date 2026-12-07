"""CLI entrypoint for grok-bench."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .compare import render_comparison_html, render_comparison_markdown
from .diff import compare_runs
from .report import render_html, render_markdown
from .runner import load_suite_file, run_suite


def cmd_run(args: argparse.Namespace) -> int:
    suite = load_suite_file(args.suite)
    result = run_suite(
        suite,
        model=args.model,
        mock=args.mock,
        timeout_s=args.timeout,
    )
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.markdown:
        print(render_markdown(result))
    else:
        s = result["summary"]
        print(
            f"[{result['suite_name']}] model={result['model']} mode={result['mode']} "
            f"passed={s['passed']}/{s['total']} ({s['pass_rate']*100:.1f}%) "
            f"avg_latency={s['avg_latency_ms']:.1f}ms est_cost=${s['estimated_cost_usd']:.6f}"
        )
    return 0 if result["summary"]["failed"] == 0 else 1


def cmd_report(args: argparse.Namespace) -> int:
    run = json.loads(Path(args.run_file).read_text(encoding="utf-8"))
    rendered = render_html(run) if args.format == "html" else render_markdown(run)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        print(f"Wrote {args.format} report to {out_path}")
    else:
        print(rendered)
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    candidate = json.loads(Path(args.candidate).read_text(encoding="utf-8"))
    delta = compare_runs(baseline, candidate)
    print(json.dumps(delta, indent=2, ensure_ascii=False))
    if args.fail_on_regression and delta["regressions"]:
        return 2
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    runs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.run_files]
    rendered = render_comparison_html(runs) if args.format == "html" else render_comparison_markdown(runs)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        print(f"Wrote {args.format} comparison report to {out_path}")
    else:
        print(rendered)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grok-bench",
        description="Zero-dependency eval & regression harness for xAI Grok models and tool-calling agents.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Execute a benchmark suite against xAI Grok API or mock replay.")
    p_run.add_argument("suite", help="Path to suite JSON file.")
    p_run.add_argument("--model", default="grok-3-mini", help="xAI Grok model name.")
    p_run.add_argument("--mock", action="store_true", help="Run deterministic offline mock replay.")
    p_run.add_argument("--timeout", type=float, default=45.0)
    p_run.add_argument("--out", help="Write full JSON results to file.")
    p_run.add_argument("--markdown", action="store_true", help="Print Markdown scorecard to stdout.")
    p_run.set_defaults(func=cmd_run)

    p_rep = sub.add_parser("report", help="Render a Markdown or HTML report from a saved run JSON.")
    p_rep.add_argument("run_file", help="Saved run JSON path.")
    p_rep.add_argument("--format", choices=["markdown", "html"], default="markdown")
    p_rep.add_argument("--out", help="Optional output file path.")
    p_rep.set_defaults(func=cmd_report)

    p_diff = sub.add_parser("diff", help="Compare baseline and candidate run JSON files for regressions.")
    p_diff.add_argument("baseline", help="Baseline run JSON.")
    p_diff.add_argument("candidate", help="Candidate run JSON.")
    p_diff.add_argument(
        "--fail-on-regression",
        action="store_true",
        help="Return exit code 2 if any previously passing case failed.",
    )
    p_diff.set_defaults(func=cmd_diff)

    p_cmp = sub.add_parser("compare", help="Generate a side-by-side multi-model Markdown or HTML matrix.")
    p_cmp.add_argument("run_files", nargs="+", help="Two or more saved run JSON files.")
    p_cmp.add_argument("--format", choices=["markdown", "html"], default="markdown")
    p_cmp.add_argument("--out", help="Optional output file path.")
    p_cmp.set_defaults(func=cmd_compare)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
