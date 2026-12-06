"""Markdown and self-contained HTML report renderers for grok-bench runs."""

from __future__ import annotations

import html
from typing import Any


def render_markdown(run: dict[str, Any]) -> str:
    s = run["summary"]
    lines = [
        f"# grok-bench Scorecard — `{run['suite_name']}`",
        "",
        f"- **Model**: `{run['model']}` (`{run['mode']}`)",
        f"- **Timestamp (UTC)**: {run['timestamp_utc']}",
        f"- **Pass Rate**: **{s['passed']}/{s['total']} ({s['pass_rate'] * 100:.1f}%)**",
        f"- **Latency**: avg `{s['avg_latency_ms']:.1f} ms` · p95 `{s['p95_latency_ms']:.1f} ms`",
        f"- **Tokens / Est. Cost**: {s['total_prompt_tokens']} in / {s['total_completion_tokens']} out · `${s['estimated_cost_usd']:.6f}`",
        "",
        "| Case ID | Category | Status | Latency (ms) | Assertions |",
        "| --- | --- | --- | ---: | --- |",
    ]
    for item in run["results"]:
        status = "PASS" if item["passed"] else "FAIL"
        if item.get("error"):
            notes = f"ERROR: {item['error']}"
        else:
            notes = "; ".join(
                f"{'✓' if a['passed'] else '✗'} {a['kind']}: {a['detail']}"
                for a in item.get("assertions", [])
            )
        notes = notes.replace("|", "\\|")
        lines.append(
            f"| `{item['case_id']}` | {item['category']} | **{status}** | {item['latency_ms']:.1f} | {notes} |"
        )
    return "\n".join(lines) + "\n"


def render_html(run: dict[str, Any]) -> str:
    s = run["summary"]
    rows = []
    for item in run["results"]:
        badge = '<span class="pill pass">PASS</span>' if item["passed"] else '<span class="pill fail">FAIL</span>'
        details = []
        if item.get("error"):
            details.append(f"ERROR: {html.escape(str(item['error']))}")
        for a in item.get("assertions", []):
            mark = "✓" if a["passed"] else "✗"
            details.append(f"{mark} <strong>{html.escape(a['kind'])}</strong>: {html.escape(a['detail'])}")
        rows.append(
            "<tr>"
            f"<td><code>{html.escape(item['case_id'])}</code></td>"
            f"<td>{html.escape(item['category'])}</td>"
            f"<td>{badge}</td>"
            f"<td>{item['latency_ms']:.1f} ms</td>"
            f"<td>{'<br/>'.join(details)}</td>"
            "</tr>"
        )

    pct = s["pass_rate"] * 100.0
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>grok-bench Report — {html.escape(str(run['suite_name']))}</title>
  <style>
    body {{ margin:0; font-family:ui-sans-serif,system-ui,sans-serif; background:#0b1017; color:#e5edf7; }}
    main {{ max-width:1040px; margin:28px auto; padding:0 20px; }}
    h1 {{ margin:0 0 6px; font-size:22px; }}
    .meta {{ color:#8ea2bc; font-size:13px; margin-bottom:20px; }}
    .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:14px; margin-bottom:22px; }}
    .kpi {{ background:#121a26; border:1px solid #223044; border-radius:10px; padding:14px; }}
    .kpi .label {{ font-size:12px; color:#8ea2bc; }}
    .kpi .val {{ font-size:22px; font-weight:700; margin-top:4px; }}
    table {{ width:100%; border-collapse:collapse; background:#121a26; border:1px solid #223044; border-radius:10px; overflow:hidden; font-size:13px; }}
    th, td {{ padding:11px 12px; border-bottom:1px solid #1f2b3d; text-align:left; vertical-align:top; }}
    th {{ background:#0f1722; color:#9bb0cb; font-weight:600; }}
    .pill {{ padding:2px 8px; border-radius:999px; font-size:11px; font-weight:700; }}
    .pass {{ background:rgba(34,197,94,0.16); color:#4ade80; }}
    .fail {{ background:rgba(239,68,68,0.16); color:#f87171; }}
  </style>
</head>
<body>
  <main>
    <h1>grok-bench — {html.escape(str(run['suite_name']))}</h1>
    <div class="meta">Model: <code>{html.escape(str(run['model']))}</code> · Mode: <code>{html.escape(str(run['mode']))}</code> · UTC: {html.escape(str(run['timestamp_utc']))}</div>
    <div class="kpis">
      <div class="kpi"><div class="label">Pass Rate</div><div class="val">{s['passed']}/{s['total']} ({pct:.1f}%)</div></div>
      <div class="kpi"><div class="label">Avg / P95 Latency</div><div class="val">{s['avg_latency_ms']:.1f} / {s['p95_latency_ms']:.1f} ms</div></div>
      <div class="kpi"><div class="label">Tokens (in / out)</div><div class="val">{s['total_prompt_tokens']} / {s['total_completion_tokens']}</div></div>
      <div class="kpi"><div class="label">Est. Cost (USD)</div><div class="val">${s['estimated_cost_usd']:.6f}</div></div>
    </div>
    <table>
      <thead><tr><th>Case ID</th><th>Category</th><th>Status</th><th>Latency</th><th>Assertions</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
  </main>
</body>
</html>
"""
