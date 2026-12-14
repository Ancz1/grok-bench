# grok-bench

[![CI](https://github.com/Ancz1/grok-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/Ancz1/grok-bench/actions/workflows/ci.yml)
[![Live Report Demo](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-38bdf8?style=flat)](https://ancz1.github.io/grok-bench/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Zero-dependency CLI evaluation, multi-model comparison, and CI regression harness for **xAI Grok** models, structured JSON outputs, and tool-calling agents.

> **View Live Interactive Multi-Model Report:** https://ancz1.github.io/grok-bench/

![grok-bench Multi-Model Comparison Dashboard](docs/screenshot-report.png)

Write declarative JSON test suites, run them live against `https://api.x.ai/v1/chat/completions` or any OpenAI-compatible `--base-url` (or deterministically offline with `--mock` in CI), compare `grok-4.7`, `gpt-6.3-astra`, `grok-4`, `grok-4-fast`, and `grok-3-mini` side-by-side, and fail pull requests automatically when prompt or model changes cause regressions. Includes [`AGENTS.md`](AGENTS.md) and [`skills/grok-bench/SKILL.md`](skills/grok-bench/SKILL.md) tailored for Grok Build and coding agents.

## Workflow

```mermaid
flowchart LR
    Suite["Eval Suite (JSON)"] --> Runner["grok-bench run"]
    Runner -- "Live (XAI_API_KEY)" --> XAI["api.x.ai/v1/chat/completions"]
    Runner -- "Offline (--mock)" --> Replay["Deterministic Replay"]
    XAI --> Eval["Assertions: JSON Schema / Tool Calls / Regex / Latency"]
    Replay --> Eval
    Eval --> RunJSON["Run Artifacts (JSON)"]
    RunJSON --> Compare["Multi-Model Matrix (grok-bench compare)"]
    RunJSON --> Diff["CI Regression Gate (grok-bench diff)"]
```

## Features

- **Zero Runtime Dependencies**: Pure Python 3.11+ standard library (`urllib`, `json`, `argparse`, `unittest`).
- **Agent-Focused Assertions**:
  - `json_schema` (valid JSON object + required keys + primitive/array/object type validation, even inside Markdown code fences)
  - `tool_call` (validates invoked function name and required argument subset)
  - `contains`, `not_contains`, `regex`, and `max_latency_ms`
- **Multi-Model Side-by-Side Comparison (`grok-bench compare`)**: Benchmark multiple Grok models on the same suite and export PR-ready Markdown tables or interactive HTML dashboards with category filtering and assertion drill-down.
- **Cost & Latency Telemetry**: Tracks per-case wall-clock latency (avg + p95), input/output token counts, and estimated USD API cost.
- **CI Regression Diffing (`grok-bench diff`)**: Detects newly broken cases across runs and exits with code `2` when `--fail-on-regression` is enabled.

## Quickstart

```bash
# Optional editable install
pip install -e .

# 0. Optional: scaffold a new eval suite template
PYTHONPATH=src python -m grok_bench init suites/my_eval.json --name my-eval-v1

# 1. Run deterministic offline replays across models (no API key needed)
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model grok-4.7 --mock --out results/grok47.json
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model gpt-6.3-astra --mock --out results/astra.json
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model grok-4 --mock --out results/grok4.json
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model grok-3-mini --mock --out results/mini.json --markdown

# 2. Generate side-by-side multi-model HTML dashboard or Markdown table
PYTHONPATH=src python -m grok_bench compare results/grok47.json results/astra.json results/grok4.json results/mini.json --format html --out results/compare.html
PYTHONPATH=src python -m grok_bench compare results/grok47.json results/astra.json --format markdown

# 3. Run live against xAI Grok API (or another OpenAI-compatible endpoint via --base-url)
export XAI_API_KEY="xai-..."
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model grok-4.7 --out results/grok47_live.json

# 4. Catch regressions in CI (exits 2 on regression)
PYTHONPATH=src python -m grok_bench diff results/grok47.json results/mini.json --fail-on-regression
```

## Running Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
