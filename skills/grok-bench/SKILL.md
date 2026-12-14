---
name: grok-bench
description: Run reproducible offline and live evaluations, multi-model comparisons (grok-4.7, gpt-6.3-astra, grok-4, grok-4-fast, grok-3-mini), and CI regression gates using grok-bench. Use when scaffolding eval suites, testing prompt changes, structured JSON schemas, tool-calling regressions, or comparing model cost and latency.
---

# grok-bench Skill

Use `grok-bench` to verify prompt/tool changes deterministically in CI before shipping or compare xAI Grok models side-by-side with zero external dependencies.

## Standard Workflow

### 1. Scaffold or Run Deterministic CI Replay (`--mock`, zero API key needed)

```bash
PYTHONPATH=src python -m grok_bench init suites/custom_eval.json --name custom-eval-v1
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model grok-4.7 --mock --out results/grok47_mock.json
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model gpt-6.3-astra --mock --out results/astra_mock.json
```

### 2. Compare Models Live (requires `XAI_API_KEY`)

```bash
export XAI_API_KEY="xai-..."
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model grok-4.7 --out results/grok47.json
PYTHONPATH=src python -m grok_bench run suites/grok_agent_eval.json --model grok-4-fast --out results/grok4fast.json
PYTHONPATH=src python -m grok_bench compare results/grok47.json results/grok4fast.json --format html --out results/compare.html
```

### 3. Enforce CI Regression Gate

Fail automatically with exit code `2` whenever any previously passing test case fails:

```bash
PYTHONPATH=src python -m grok_bench diff results/baseline.json results/candidate.json --fail-on-regression
```

## Notes for Agents

- Built-in pricing includes `grok-4.7` (`$2.00 / $6.00` per 1M input/output tokens under 200k prompt context), `gpt-6.3-astra` (`$8.00 / $40.00` Grok Build rate), `grok-4`, `grok-4-fast`, `grok-3`, and `grok-3-mini`.
- Pass `--base-url` on `run` to target any OpenAI-compatible endpoint alongside xAI's default `https://api.x.ai/v1`.
- Override per-model pricing in long-context suites (>200k tokens) via `"pricing_overrides": {"grok-4.7": [4.0, 12.0]}` inside the suite JSON.
- Exit codes: `0` = all cases passed, `1` = suite case failure, `2` = regression detected by `diff --fail-on-regression`.
