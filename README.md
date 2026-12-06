# grok-bench

Zero-dependency CLI evaluation & regression harness for **xAI Grok** models, structured JSON outputs, and tool-calling agents.

Write declarative JSON test suites, run them live against `https://api.x.ai/v1/chat/completions` (or deterministically offline with `--mock` in CI), generate Markdown / HTML scorecards, and fail pull requests automatically when prompt or model changes cause regressions.

## Workflow

```mermaid
flowchart LR
    Suite["Eval Suite (JSON)"] --> Runner["grok-bench run"]
    Runner -- "Live (XAI_API_KEY)" --> XAI["api.x.ai/v1/chat/completions"]
    Runner -- "Offline (--mock)" --> Replay["Deterministic Replay"]
    XAI --> Eval["Assertions: JSON Schema / Tool Calls / Regex / Latency"]
    Replay --> Eval
    Eval --> RunJSON["Run Artifact (JSON)"]
    RunJSON --> Report["Markdown / HTML Scorecard"]
    RunJSON --> Diff["CI Regression Gate (grok-bench diff)"]
```

## Features

- **Zero Runtime Dependencies**: Pure Python 3.11+ standard library (`urllib`, `json`, `argparse`, `unittest`).
- **Agent-Focused Assertions**:
  - `json_schema` (valid JSON object + required keys + primitive/array/object type validation, even inside Markdown code fences)
  - `tool_call` (validates invoked function name and required argument subset)
  - `contains`, `not_contains`, `regex`, and `max_latency_ms`
- **Cost & Latency Telemetry**: Tracks per-case wall-clock latency (avg + p95), input/output token counts, and estimated USD API cost.
- **PR-Ready Reports & Regression Diffing**: Export Markdown scorecards or self-contained HTML dashboards, and run `grok-bench diff baseline.json candidate.json --fail-on-regression` in CI.

## Quickstart

```bash
# Optional editable install
pip install -e .

# 1. Run deterministic offline replay (no API key needed)
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json \
  --model grok-3-mini --mock --out results/mock_run.json --markdown

# 2. Run live against xAI Grok API
export XAI_API_KEY="xai-..."
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json \
  --model grok-4 --out results/grok4_run.json

# 3. Render self-contained HTML report
PYTHONPATH=src python -m grok_bench report results/mock_run.json \
  --format html --out results/report.html

# 4. Catch regressions between two runs (exits 2 on regression)
PYTHONPATH=src python -m grok_bench diff results/base.json results/candidate.json --fail-on-regression
```

## Running Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
