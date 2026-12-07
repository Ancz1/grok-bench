# AGENTS.md — grok-bench

Instructions for coding agents (Grok Build, Claude Code, Cursor, etc.) contributing to `grok-bench`.

## Architecture & Constraints

- **Zero Runtime Dependencies**: Keep `src/grok_bench/` strictly on the Python 3.11+ standard library so `grok-bench` runs reliably inside any CI runner.
- **Offline Determinism**: Every new suite or assertion type must work cleanly with `--mock` in CI and with live xAI Grok API calls (`https://api.x.ai/v1/chat/completions`) when `XAI_API_KEY` is set.
- **CI Exit Codes**:
  - `grok-bench run` returns `0` when all cases pass and `1` when any case fails.
  - `grok-bench diff --fail-on-regression` returns `2` when any previously passing case regresses.

## Verification Commands

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model grok-3-mini --mock --out results/mini.json
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model grok-4 --mock --out results/grok4.json
PYTHONPATH=src python -m grok_bench compare results/grok4.json results/mini.json --format markdown
```

## Layout

- `src/grok_bench/assertions.py` — `json_schema`, `tool_call`, `contains`, `not_contains`, `regex`, `max_latency_ms`.
- `src/grok_bench/runner.py` — Live xAI API client, token/cost telemetry, and deterministic mock replay.
- `src/grok_bench/report.py` — Single-run Markdown and HTML scorecards.
- `src/grok_bench/compare.py` — Multi-model side-by-side comparison matrix (Markdown & interactive HTML).
- `src/grok_bench/diff.py` — Baseline vs. candidate regression detector for CI gating.
