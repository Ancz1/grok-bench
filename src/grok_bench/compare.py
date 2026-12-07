"""Multi-model side-by-side comparison matrix and interactive HTML dashboard."""

from __future__ import annotations

import html
import json
from typing import Any


def build_comparison_matrix(runs: list[dict[str, Any]]) -> dict[str, Any]:
    if not runs:
        raise ValueError("At least one run is required for comparison")

    case_order: list[str] = []
    case_categories: dict[str, str] = {}
    for run in runs:
        for item in run.get("results", []):
            cid = str(item["case_id"])
            if cid not in case_categories:
                case_order.append(cid)
                case_categories[cid] = str(item.get("category", "general"))

    models: list[dict[str, Any]] = []
    for run in runs:
        s = run["summary"]
        models.append(
            {
                "model": str(run.get("model", "unknown")),
                "mode": str(run.get("mode", "live")),
                "suite_name": str(run.get("suite_name", "")),
                "timestamp_utc": str(run.get("timestamp_utc", "")),
                "passed": int(s["passed"]),
                "total": int(s["total"]),
                "pass_rate": float(s["pass_rate"]),
                "avg_latency_ms": float(s["avg_latency_ms"]),
                "p95_latency_ms": float(s["p95_latency_ms"]),
                "total_prompt_tokens": int(s["total_prompt_tokens"]),
                "total_completion_tokens": int(s["total_completion_tokens"]),
                "estimated_cost_usd": float(s["estimated_cost_usd"]),
            }
        )

    rows: list[dict[str, Any]] = []
    for cid in case_order:
        cells: list[dict[str, Any]] = []
        for run in runs:
            hit = next((r for r in run.get("results", []) if r["case_id"] == cid), None)
            if hit is None:
                cells.append({"status": "MISSING", "latency_ms": None, "assertions": []})
            else:
                cells.append(
                    {
                        "status": "PASS" if hit["passed"] else "FAIL",
                        "latency_ms": hit["latency_ms"],
                        "cost_usd": hit["estimated_cost_usd"],
                        "assertions": hit.get("assertions", []),
                        "error": hit.get("error"),
                    }
                )
        rows.append({"case_id": cid, "category": case_categories[cid], "cells": cells})

    return {
        "suite_name": str(runs[0].get("suite_name", "grok-eval")),
        "models": models,
        "cases": rows,
    }


def render_comparison_markdown(runs: list[dict[str, Any]]) -> str:
    matrix = build_comparison_matrix(runs)
    lines = [
        f"# grok-bench Multi-Model Comparison — `{matrix['suite_name']}`",
        "",
        "| Model | Mode | Pass Rate | Avg Latency | P95 Latency | Tokens (in/out) | Est. Cost (USD) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for m in matrix["models"]:
        lines.append(
            f"| `{m['model']}` | {m['mode']} | **{m['passed']}/{m['total']} ({m['pass_rate']*100:.1f}%)** | "
            f"{m['avg_latency_ms']:.1f} ms | {m['p95_latency_ms']:.1f} ms | "
            f"{m['total_prompt_tokens']}/{m['total_completion_tokens']} | `${m['estimated_cost_usd']:.6f}` |"
        )

    lines.append("")
    header_models = " | ".join(f"`{m['model']}`" for m in matrix["models"])
    sep = " | ".join("---" for _ in matrix["models"])
    lines.append(f"| Case ID | Category | {header_models} |")
    lines.append(f"| --- | --- | {sep} |")
    for row in matrix["cases"]:
        cells = []
        for c in row["cells"]:
            if c["status"] == "MISSING":
                cells.append("—")
            else:
                cells.append(f"**{c['status']}** ({c['latency_ms']:.0f}ms)")
        lines.append(f"| `{row['case_id']}` | {row['category']} | {' | '.join(cells)} |")
    return "\n".join(lines) + "\n"


def render_comparison_html(runs: list[dict[str, Any]]) -> str:
    matrix = build_comparison_matrix(runs)
    max_lat = max((m["avg_latency_ms"] for m in matrix["models"]), default=1.0) or 1.0
    categories = sorted({c["category"] for c in matrix["cases"]})
    matrix_json = json.dumps(matrix, ensure_ascii=False).replace("</", "<\\/")

    cards_html = []
    for m in matrix["models"]:
        pct = m["pass_rate"] * 100.0
        lat_width = max(8.0, min(100.0, (m["avg_latency_ms"] / max_lat) * 100.0))
        cards_html.append(
            f"""
            <div class="model-card">
              <div class="m-head">
                <span class="m-name">{html.escape(m['model'])}</span>
                <span class="badge">{html.escape(m['mode'])}</span>
              </div>
              <div class="m-score">{m['passed']}/{m['total']} <span>({pct:.1f}%)</span></div>
              <div class="bar-label">Avg latency: {m['avg_latency_ms']:.1f} ms · P95: {m['p95_latency_ms']:.1f} ms</div>
              <div class="bar-track"><div class="bar-fill" style="width:{lat_width:.1f}%"></div></div>
              <div class="m-meta">Tokens: {m['total_prompt_tokens']} in / {m['total_completion_tokens']} out · Est. ${m['estimated_cost_usd']:.6f}</div>
            </div>
            """
        )

    cat_buttons = "".join(
        f'<button class="filter-btn" data-cat="{html.escape(cat)}">{html.escape(cat)}</button>'
        for cat in categories
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>grok-bench — Multi-Model Comparison ({html.escape(matrix['suite_name'])})</title>
  <style>
    :root {{
      --bg: #080d14;
      --surface: #0f1724;
      --surface-2: #152133;
      --border: #23334b;
      --text: #e8effa;
      --muted: #8ea3c1;
      --accent: #38bdf8;
      --pass: #22c55e;
      --fail: #ef4444;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: radial-gradient(circle at top left, #132238 0%, var(--bg) 52%);
      color: var(--text);
      font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
      line-height: 1.5;
    }}
    header {{
      border-bottom: 1px solid var(--border);
      background: rgba(10, 16, 26, 0.88);
      padding: 15px 24px;
    }}
    .header-inner {{
      max-width: 1160px; margin: 0 auto;
      display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;
    }}
    header h1 {{ margin: 0; font-size: 18px; }}
    header p {{ margin: 2px 0 0; font-size: 12px; color: var(--muted); }}
    .nav-links {{ display: flex; gap: 10px; }}
    .chip {{
      font-size: 12px; padding: 5px 11px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--surface);
      color: var(--text); text-decoration: none;
    }}
    .chip.accent {{ background: rgba(56,189,248,0.14); color: var(--accent); border-color: rgba(56,189,248,0.35); }}
    main {{ max-width: 1160px; margin: 22px auto 40px; padding: 0 24px; display: grid; gap: 18px; }}
    .models-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }}
    .model-card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 12px; padding: 16px;
    }}
    .m-head {{ display: flex; justify-content: space-between; align-items: center; }}
    .m-name {{ font-weight: 700; font-size: 15px; font-family: ui-monospace, monospace; }}
    .badge {{
      font-size: 11px; padding: 2px 8px; border-radius: 999px;
      background: rgba(56,189,248,0.14); color: var(--accent);
    }}
    .m-score {{ font-size: 26px; font-weight: 800; margin: 8px 0 6px; }}
    .m-score span {{ font-size: 14px; font-weight: 500; color: var(--muted); }}
    .bar-label {{ font-size: 12px; color: var(--muted); }}
    .bar-track {{
      height: 7px; border-radius: 999px; background: #0a1019;
      margin: 6px 0 8px; overflow: hidden; border: 1px solid var(--border);
    }}
    .bar-fill {{ height: 100%; background: linear-gradient(90deg, #38bdf8, #818cf8); border-radius: 999px; }}
    .m-meta {{ font-size: 12px; color: var(--muted); }}
    .panel {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 14px; padding: 18px 20px;
    }}
    .toolbar {{
      display: flex; justify-content: space-between; align-items: center;
      gap: 10px; flex-wrap: wrap; margin-bottom: 12px;
    }}
    .filters {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    .filter-btn {{
      padding: 6px 11px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--surface-2); color: var(--text); cursor: pointer; font-size: 12px;
    }}
    .filter-btn.active {{ background: var(--accent); color: #051320; border-color: transparent; font-weight: 700; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }}
    th {{ color: var(--muted); font-size: 12px; font-weight: 600; }}
    tr.clickable {{ cursor: pointer; }}
    tr.clickable:hover {{ background: rgba(56,189,248,0.06); }}
    .pill {{ padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; display: inline-block; }}
    .PASS {{ background: rgba(34,197,94,0.16); color: #4ade80; }}
    .FAIL {{ background: rgba(239,68,68,0.16); color: #f87171; }}
    .MISSING {{ background: rgba(148,163,184,0.16); color: #94a3b8; }}
    pre {{
      margin: 12px 0 0; padding: 12px; border-radius: 10px;
      background: #070c13; border: 1px solid var(--border);
      font-size: 12px; color: #cbd5e1; overflow: auto;
    }}
  </style>
</head>
<body>
  <header>
    <div class="header-inner">
      <div>
        <h1>grok-bench <span style="color:var(--accent);font-weight:500;">v0.1.1</span> — {html.escape(matrix['suite_name'])}</h1>
        <p>Zero-Dependency Multi-Model Evaluation, Tool-Call Assertions &amp; CI Regression Matrix</p>
      </div>
      <div class="nav-links">
        <span class="chip accent">Generated Report Demo</span>
        <a class="chip" href="https://github.com/Ancz1/grok-bench" target="_blank" rel="noreferrer">GitHub Repo</a>
        <a class="chip" href="https://ancz1.github.io/grok-erp-copilot/" target="_blank" rel="noreferrer">grok-erp-copilot Demo</a>
      </div>
    </div>
  </header>
  <main>
    <section class="models-grid">
      {''.join(cards_html)}
    </section>
    <section class="panel">
      <div class="toolbar">
        <strong>Per-Case Assertion Matrix (click any row to inspect assertions)</strong>
        <div class="filters">
          <button class="filter-btn active" data-cat="ALL">All Categories</button>
          {cat_buttons}
        </div>
      </div>
      <table>
        <thead>
          <tr>
            <th>Case ID</th>
            <th>Category</th>
            {''.join(f"<th><code>{html.escape(m['model'])}</code></th>" for m in matrix['models'])}
          </tr>
        </thead>
        <tbody id="matrixBody"></tbody>
      </table>
      <pre id="inspector">Click any benchmark row above to inspect per-model assertion telemetry...</pre>
    </section>
  </main>
  <script>
    const MATRIX = {matrix_json};
    let activeCat = "ALL";

    function renderTable() {{
      const tbody = document.getElementById("matrixBody");
      tbody.innerHTML = "";
      const filtered = activeCat === "ALL"
        ? MATRIX.cases
        : MATRIX.cases.filter((c) => c.category === activeCat);
      for (const row of filtered) {{
        const tr = document.createElement("tr");
        tr.className = "clickable";
        const cells = row.cells.map((cell) => {{
          const lat = cell.latency_ms != null ? ` <span style="color:var(--muted);font-size:11px;">${{cell.latency_ms.toFixed(0)}}ms</span>` : "";
          return `<td><span class="pill ${{cell.status}}">${{cell.status}}</span>${{lat}}</td>`;
        }}).join("");
        tr.innerHTML = `<td><code>${{row.case_id}}</code></td><td>${{row.category}}</td>${{cells}}`;
        tr.onclick = () => {{
          const detail = {{
            case_id: row.case_id,
            category: row.category,
            models: MATRIX.models.map((m, i) => ({{
              model: m.model,
              status: row.cells[i].status,
              latency_ms: row.cells[i].latency_ms,
              assertions: row.cells[i].assertions,
              error: row.cells[i].error || null
            }}))
          }};
          document.getElementById("inspector").textContent = JSON.stringify(detail, null, 2);
        }};
        tbody.appendChild(tr);
      }}
      if (filtered.length && tbody.firstChild) tbody.firstChild.click();
    }}

    document.querySelectorAll(".filter-btn").forEach((btn) => {{
      btn.onclick = () => {{
        document.querySelectorAll(".filter-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeCat = btn.dataset.cat;
        renderTable();
      }};
    }});
    renderTable();
  </script>
</body>
</html>
"""
