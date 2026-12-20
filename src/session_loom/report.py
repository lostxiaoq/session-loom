"""Self-contained Executive AI Coding Telemetry Report (`session-loom report`).

Combines multi-agent KPIs, 20-week activity heatmap, Project Portfolio,
Spend by Model, What-If Model Cost Simulator, Tool & MCP Server Reliability,
and Friction Hotspots into a single auto-redacted offline HTML (Print-to-PDF
ready) or GitHub-Flavored Markdown briefing.
"""

from __future__ import annotations

import datetime as dt
import json
from typing import Any

from .analytics import compute_analytics, compute_waste_leaderboard
from .projects import list_project_portfolio
from .redactor import redact_text
from .store import SessionStore
from .tools_telemetry import compute_tool_telemetry
from .whatif import simulate_model_costs


def _clean(text: str) -> str:
    return redact_text(text or "", anonymize_home=True).text


def build_report_data(
    store: SessionStore,
    *,
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
) -> dict[str, Any]:
    """Assemble redacted cross-agent telemetry for HTML, Markdown, or JSON reporting."""
    stats = compute_analytics(store, agent=agent, project=project, since=since)
    projects = list_project_portfolio(store, sort_by="cost", agent=agent, since=since, limit=12)
    if project:
        projects = [p for p in projects if p["project"] == project]
    whatif = simulate_model_costs(store, agent=agent, project=project, since=since)
    tools = compute_tool_telemetry(store, agent=agent, project=project, since=since, limit=12)
    waste = compute_waste_leaderboard(store, agent=agent, project=project, since=since, limit=6)

    for w in waste:
        w["title"] = _clean(str(w.get("title") or ""))
        w["top_finding"] = _clean(str(w.get("top_finding") or ""))
    for p in projects:
        p["project"] = _clean(str(p.get("project") or "(unknown)"))

    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "filters": {"agent": agent, "project": project, "since": since},
        "stats": stats,
        "projects": projects,
        "whatif": whatif,
        "tools": tools,
        "waste": waste,
    }


def _fmt_tok(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _fmt_usd(v: float) -> str:
    av = abs(v)
    if av >= 1000:
        s = f"${av:,.0f}"
    elif av >= 10:
        s = f"${av:.1f}"
    else:
        s = f"${av:.2f}"
    return f"-{s}" if v < 0 else s


def render_report_markdown(report: dict[str, Any]) -> str:
    """Render an auto-redacted GitHub-Flavored Markdown executive telemetry briefing."""
    st = report["stats"]
    usage = st.get("usage") or {}
    flt = report.get("filters") or {}
    scope_bits = [f"{k}={v}" for k, v in flt.items() if v]
    scope = ", ".join(scope_bits) if scope_bits else "All time · All agents"

    lines = [
        "# AI Coding Telemetry Report",
        "",
        f"_Generated locally by `session-loom` ({report.get('generated_at', '')}) · Scope: {scope}_",
        "",
        "## Executive Summary",
        "",
        "| Metric | Value |",
        "| :--- | ---: |",
        f"| Sessions | {st.get('total_sessions', 0)} |",
        f"| Total Turns | {_fmt_tok(int(st.get('total_turns', 0)))} |",
        f"| Tool Calls | {_fmt_tok(int(st.get('total_tool_calls', 0)))} |",
        f"| Total Tokens | {_fmt_tok(int(usage.get('total_tokens', 0)))} |",
        f"| Prompt Cache Hit | {int(round(float(usage.get('cache_hit_ratio', 0.0)) * 100))}% |",
        f"| Est. API Spend | {_fmt_usd(float(st.get('estimated_cost_usd', 0.0)))} |",
        f"| Saved via Prompt Cache | {_fmt_usd(float(st.get('cache_savings_usd', 0.0)))} |",
        f"| Active Days / Longest Streak | {st.get('active_days', 0)}d / {st.get('longest_streak_days', 0)}d |",
        "",
    ]

    projects = report.get("projects") or []
    if projects:
        lines.extend(
            [
                "## Project Portfolio",
                "",
                "| Project | Sessions | Tokens | Cache | Est. Spend | Cache Saved | Errors | Agents |",
                "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
            ]
        )
        for p in projects[:10]:
            cp = f"{int(round(float(p.get('cache_hit_ratio', 0.0)) * 100))}%"
            ags = ", ".join(p.get("agents") or [])
            lines.append(
                f"| `{p['project']}` | {p['sessions']} | {_fmt_tok(int(p['total_tokens']))} | "
                f"{cp} | {_fmt_usd(float(p['estimated_cost_usd']))} | "
                f"{_fmt_usd(float(p['cache_savings_usd']))} | {p['errors']} | {ags} |"
            )
        lines.append("")

    whatif = report.get("whatif") or {}
    scenarios = whatif.get("scenarios") or []
    if scenarios:
        lines.extend(
            [
                "## What-If Model Cost Simulator",
                "",
                f"_Re-pricing exact token & cache split against actual {_fmt_usd(float(whatif.get('actual_cost_usd', 0.0)))} spend:_",
                "",
                "| Model | Simulated Spend | vs Actual | Delta % | Cache Saved |",
                "| :--- | ---: | ---: | ---: | ---: |",
            ]
        )
        for sc in scenarios:
            d_usd = float(sc["delta_usd"])
            sign = "+" if d_usd > 0 else ""
            lines.append(
                f"| {sc['label']} | {_fmt_usd(float(sc['simulated_cost_usd']))} | "
                f"{sign}{_fmt_usd(d_usd)} | {float(sc['delta_pct']):+.1f}% | "
                f"{_fmt_usd(float(sc['cache_savings_usd']))} |"
            )
        lines.append("")

    tools = report.get("tools") or {}
    t_rows = tools.get("tools") or []
    if t_rows:
        lines.extend(
            [
                "## Tool & MCP Server Reliability",
                "",
                f"Total calls: **{tools.get('total_calls', 0)}** · Unique tools: **{tools.get('unique_tools', 0)}** · "
                f"Error rate: **{round(float(tools.get('error_rate', 0.0)) * 100, 1)}%**",
                "",
                "| Tool | Category | Calls | Errors | Fail Rate |",
                "| :--- | :--- | ---: | ---: | ---: |",
            ]
        )
        for t in t_rows[:8]:
            lines.append(
                f"| `{t['name']}` | {t['kind']} | {t['calls']} | {t['errors']} | "
                f"{round(float(t.get('error_rate', 0.0)) * 100, 1)}% |"
            )
        lines.append("")

    waste = report.get("waste") or []
    if waste:
        lines.extend(["## Friction & Cost Hotspots", ""])
        for w in waste[:5]:
            lines.append(
                f"- **[{w['grade']}]** `{w['title']}` ({_fmt_usd(float(w.get('estimated_cost_usd', 0.0)))}) — {w['top_finding']}"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_report_html(report: dict[str, Any]) -> str:
    """Render a zero-dependency, Dark/Light & Print-to-PDF ready executive HTML telemetry report."""
    payload_json = (
        json.dumps(report, ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>AI Coding Telemetry Report — session-loom</title>
<style>
  :root {{
    --bg:#0d1117; --surface:#151b23; --surface-2:#1d2530; --border:#2a3342;
    --text:#e6edf3; --text-2:#c4cfdb; --muted:#8b949e; --accent:#58a6ff;
    --ok:#3fb950; --warn:#d29922; --err:#f85149;
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
  }}
  [data-theme="light"] {{
    --bg:#f6f5f1; --surface:#ffffff; --surface-2:#f0eee8; --border:#dcd8ce;
    --text:#1c1f24; --text-2:#374151; --muted:#6b7280; --accent:#1d64d8;
    --ok:#15803d; --warn:#b45309; --err:#b91c1c;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text); font-family:var(--sans); line-height:1.5; }}
  .wrap {{ max-width: 1080px; margin: 0 auto; padding: 24px 18px 56px; }}
  .top {{ display:flex; align-items:flex-start; justify-content:space-between; gap:12px; flex-wrap:wrap; margin-bottom:18px; }}
  h1 {{ margin:0; font-size:22px; letter-spacing:-.02em; }}
  .sub {{ font-size:12.5px; color:var(--muted); margin-top:4px; font-family:var(--mono); }}
  .actions {{ display:flex; gap:8px; flex-wrap:wrap; }}
  .btn {{ background:var(--surface-2); color:var(--text); border:1px solid var(--border); border-radius:7px; padding:6px 12px; font-size:12.5px; cursor:pointer; font-family:var(--sans); }}
  .btn.primary {{ background:var(--accent); color:#fff; border-color:var(--accent); }}
  .btn:hover {{ border-color:var(--accent); }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(132px, 1fr)); gap:10px; margin-bottom:16px; }}
  .kpi {{ background:var(--surface); border:1px solid var(--border); border-radius:10px; padding:11px 14px; }}
  .kpi .k {{ font-size:10.5px; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); }}
  .kpi .v {{ font-size:20px; font-weight:700; font-family:var(--mono); font-variant-numeric:tabular-nums; margin-top:2px; }}
  .card {{ background:var(--surface); border:1px solid var(--border); border-radius:10px; padding:15px 16px; margin-bottom:14px; break-inside:avoid; min-width:0; }}
  .card-head {{ display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; margin-bottom:11px; }}
  .card h2 {{ margin:0; font-size:12.5px; text-transform:uppercase; letter-spacing:.05em; color:var(--muted); }}
  .pill {{ font-family:var(--mono); font-size:11px; color:var(--text-2); background:var(--surface-2); border:1px solid var(--border); border-radius:999px; padding:2px 8px; }}
  .grid-2 {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 440px), 1fr)); gap:14px; }}
  .row {{ display:grid; grid-template-columns:minmax(130px, 200px) minmax(50px, 1fr) auto; align-items:center; gap:10px; padding:5px 0; font-size:12px; border-bottom:1px solid color-mix(in srgb, var(--border) 50%, transparent); }}
  .row:last-child {{ border-bottom:none; }}
  .track {{ height:8px; border-radius:999px; background:var(--surface-2); overflow:hidden; }}
  .fill {{ height:100%; border-radius:999px; }}
  .val {{ font-family:var(--mono); font-size:11.5px; color:var(--text-2); text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
  .hm-grid {{ display:grid; grid-template-columns:repeat(20, 1fr); gap:4px; }}
  .hm-col {{ display:grid; grid-template-rows:repeat(7, 1fr); gap:4px; }}
  .hm-cell {{ aspect-ratio:1; border-radius:3px; background:var(--surface-2); }}
  .dot {{ display:inline-block; width:7px; height:7px; border-radius:50%; }}
  footer {{ margin-top:24px; text-align:center; font-size:12px; color:var(--muted); }}
  footer a {{ color:var(--accent); text-decoration:none; }}
  @media (max-width: 640px) {{
    .row {{ grid-template-columns: 1fr; gap: 4px; }}
    .val {{ text-align:left; white-space:normal; }}
  }}
  @media print {{
    :root {{ --bg:#ffffff; --surface:#ffffff; --surface-2:#f3f4f6; --border:#d1d5db; --text:#111827; --text-2:#374151; --muted:#6b7280; }}
    .actions {{ display:none !important; }}
    .wrap {{ padding: 0; max-width: none; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div>
      <h1>AI Coding Telemetry Report</h1>
      <div class="sub" id="sub-line"></div>
    </div>
    <div class="actions">
      <button type="button" class="btn" id="btn-theme">Light Theme</button>
      <button type="button" class="btn primary" id="btn-print">Print / Save PDF</button>
    </div>
  </div>
  <div class="kpis" id="kpis"></div>
  <div id="sections"></div>
  <footer>Generated 100% locally &amp; auto-redacted by <a href="https://github.com/lostxiaoq/session-loom" target="_blank" rel="noopener">session-loom</a></footer>
</div>
<script>
const R = {payload_json};
const COLORS = {{ claude:'#d97757', codex:'#10a37f', antigravity:'#4285f4', gemini:'#1a73e8', pi:'#8b5cf6', opencode:'#06b6d4', hermes:'#ec4899', cursor:'#f59e0b', cline:'#22c55e', aider:'#f97316', copilot:'#6366f1', continue:'#14b8a6', roo:'#a855f7', kilo:'#ef4444', goose:'#eab308', crush:'#f43f5e' }};
const KIND_COLORS = {{ shell:'#f59e0b', read:'#3b82f6', write:'#10b981', search:'#8b5cf6', web:'#06b6d4', other:'#64748b' }};
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));
const fmtTok = n => n >= 1e9 ? (n/1e9).toFixed(2)+'B' : n >= 1e6 ? (n/1e6).toFixed(1)+'M' : n >= 1e3 ? (n/1e3).toFixed(1)+'K' : String(n||0);
const fmtUsd = v => {{ const a = Math.abs(Number(v||0)); const s = a >= 1000 ? '$'+Math.round(a).toLocaleString() : a >= 10 ? '$'+a.toFixed(1) : '$'+a.toFixed(2); return v < 0 ? '-'+s : s; }};

const st = R.stats || {{}};
const u = st.usage || {{}};
const flt = Object.entries(R.filters || {{}}).filter(([, v]) => v).map(([k, v]) => `${{k}}=${{v}}`);
document.getElementById('sub-line').textContent = `${{R.generated_at || ''}} · Scope: ${{flt.length ? flt.join(' · ') : 'All time · All 16 agents'}}`;

document.getElementById('kpis').innerHTML = [
  ['Sessions', st.total_sessions || 0],
  ['Total Turns', fmtTok(st.total_turns || 0)],
  ['Tool Calls', fmtTok(st.total_tool_calls || 0)],
  ['Total Tokens', fmtTok(u.total_tokens || 0)],
  ['Cache Hit', Math.round((u.cache_hit_ratio || 0) * 100) + '%'],
  ['Est. Spend', fmtUsd(st.estimated_cost_usd || 0)],
  ['Cache Saved', fmtUsd(st.cache_savings_usd || 0), 'var(--ok)'],
].map(([k, v, col]) => `<div class="kpi"><div class="k">${{k}}</div><div class="v"${{col ? ` style="color:${{col}}"` : ''}}>${{v}}</div></div>`).join('');

function buildHeatmap() {{
  const hm = st.heatmap_days || st.by_day || [];
  const byDay = Object.fromEntries(hm.map(d => [d.day, d]));
  const maxS = Math.max(1, ...hm.map(d => d.sessions || 0));
  const anchor = hm.length ? new Date(hm[hm.length - 1].day + 'T00:00:00Z') : new Date();
  const cols = [];
  for (let w = 19; w >= 0; w--) {{
    const cells = [];
    for (let d = 0; d < 7; d++) {{
      const dtObj = new Date(anchor.getTime() - ((w * 7) + (6 - d)) * 86400000);
      const iso = dtObj.toISOString().slice(0, 10);
      const hit = byDay[iso];
      let bg = 'var(--surface-2)';
      if (hit && hit.sessions > 0) {{
        const ratio = hit.sessions / maxS;
        bg = ratio > 0.75 ? '#3fb950' : ratio > 0.45 ? '#2ea043' : ratio > 0.2 ? '#196c2e' : '#0e4429';
      }}
      cells.push(`<div class="hm-cell" style="background:${{bg}}" title="${{iso}}: ${{hit ? `${{hit.sessions}} sess · ${{fmtTok(hit.tokens||0)}} tok` : '0 sessions'}}"></div>`);
    }}
    cols.push(`<div class="hm-col">${{cells.join('')}}</div>`);
  }}
  return `<div class="card">
    <div class="card-head">
      <h2>20-Week Multi-Agent Activity Heatmap</h2>
      <span class="pill">${{st.active_days || hm.length}} active days · ${{st.longest_streak_days || 0}}d longest streak</span>
    </div>
    <div class="hm-grid">${{cols.join('')}}</div>
  </div>`;
}}

function buildProjects() {{
  const list = R.projects || [];
  if (!list.length) return '';
  const maxC = Math.max(0.0001, ...list.map(p => Number(p.estimated_cost_usd || 0)));
  const rows = list.map(p => {{
    const pct = Math.max(3, (Number(p.estimated_cost_usd || 0) / maxC) * 100);
    const dots = (p.agents || []).slice(0, 4).map(a => `<span class="dot" style="background:${{COLORS[a]||'#64748b'}}" title="${{esc(a)}}"></span>`).join(' ');
    const sav = (p.cache_savings_usd || 0) >= 0.005 ? ` · <span style="color:var(--ok)">saved ${{fmtUsd(p.cache_savings_usd)}}</span>` : '';
    const err = (p.errors || 0) > 0 ? ` · <span style="color:var(--warn)">${{p.errors}} err</span>` : '';
    return `<div class="row">
      <div style="min-width:0">
        <div style="display:flex;align-items:center;gap:5px"><strong style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${{esc(p.project)}}</strong>${{dots}}</div>
        <div style="font-family:var(--mono);font-size:10.5px;color:var(--muted)">${{esc(p.top_model || (p.agents||[]).join(', '))}} · ${{(p.last_active||'').slice(0,10)}}</div>
      </div>
      <div class="track"><div class="fill" style="width:${{pct.toFixed(1)}}%;background:var(--accent)"></div></div>
      <div class="val">${{p.sessions}} sess · ${{fmtTok(p.total_tokens||0)}} · ${{Math.round((p.cache_hit_ratio||0)*100)}}% · <strong>${{fmtUsd(p.estimated_cost_usd)}}</strong>${{sav}}${{err}}</div>
    </div>`;
  }}).join('');
  return `<div class="card"><div class="card-head"><h2>Project Portfolio</h2><span class="pill">${{list.length}} project(s)</span></div>${{rows}}</div>`;
}}

function buildAgentAndModelGrid() {{
  const ags = st.by_agent || [];
  const maxAg = Math.max(1, ...ags.map(a => a.sessions || 0));
  const agHtml = ags.map(a => `<div class="row">
    <span><strong style="color:${{COLORS[a.agent]||'var(--accent)'}}">${{esc(a.agent)}}</strong></span>
    <div class="track"><div class="fill" style="width:${{((a.sessions/maxAg)*100).toFixed(1)}}%;background:${{COLORS[a.agent]||'var(--accent)'}}"></div></div>
    <div class="val">${{a.sessions}} sess · ${{fmtUsd(a.estimated_cost_usd)}}</div>
  </div>`).join('') || '<div style="color:var(--muted);font-size:12px">No agent data.</div>';

  const mdls = (st.by_model || []).filter(m => m.model && m.model !== '(unknown)').slice(0, 8);
  const maxM = Math.max(0.0001, ...mdls.map(m => Number(m.estimated_cost_usd || 0)));
  const mdlHtml = mdls.map(m => `<div class="row">
    <span style="font-family:var(--mono);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><strong>${{esc(m.model)}}</strong></span>
    <div class="track"><div class="fill" style="width:${{Math.max(3, (Number(m.estimated_cost_usd||0)/maxM)*100).toFixed(1)}}%;background:var(--accent)"></div></div>
    <div class="val">${{m.sessions}} sess · ${{fmtTok(m.total_tokens||0)}} · ${{fmtUsd(m.estimated_cost_usd)}}</div>
  </div>`).join('') || '<div style="color:var(--muted);font-size:12px">No model metadata.</div>';

  return `<div class="grid-2">
    <div class="card"><div class="card-head"><h2>Spend &amp; Sessions by Agent</h2><span class="pill">${{ags.length}} agent(s)</span></div>${{agHtml}}</div>
    <div class="card"><div class="card-head"><h2>Spend &amp; Tokens by Model</h2><span class="pill" style="color:var(--ok)">saved ${{fmtUsd(st.cache_savings_usd||0)}}</span></div>${{mdlHtml}}</div>
  </div>`;
}}

function buildWhatIf() {{
  const wi = R.whatif || {{}};
  const scs = wi.scenarios || [];
  if (!scs.length) return '';
  const maxS = Math.max(0.0001, Number(wi.actual_cost_usd || 0), ...scs.map(x => Number(x.simulated_cost_usd || 0)));
  const rows = scs.map(sc => {{
    const d = Number(sc.delta_usd || 0);
    const pct = Math.max(2, (Number(sc.simulated_cost_usd || 0) / maxS) * 100);
    const col = d < -0.0005 ? 'var(--ok)' : (d > 0.0005 ? 'var(--warn)' : 'var(--muted)');
    const sign = d > 0 ? '+' : '';
    return `<div class="row">
      <span style="font-family:var(--mono);font-size:11.5px"><strong>${{esc(sc.label)}}</strong></span>
      <div class="track"><div class="fill" style="width:${{pct.toFixed(1)}}%;background:${{col}}"></div></div>
      <div class="val">${{fmtUsd(sc.simulated_cost_usd)}} · <span style="color:${{col}}">${{sign}}${{Number(sc.delta_pct||0).toFixed(0)}}% (${{sign}}${{fmtUsd(d)}})</span></div>
    </div>`;
  }}).join('');
  return `<div class="card"><div class="card-head"><h2>What-If Model Cost Simulator</h2><span class="pill">Actual: ${{fmtUsd(wi.actual_cost_usd||0)}}</span></div>${{rows}}</div>`;
}}

function buildToolsAndWaste() {{
  const tl = R.tools || {{}};
  const tList = (tl.tools || []).slice(0, 8);
  const maxTC = Math.max(1, ...tList.map(t => t.calls || 0));
  const tRows = tList.map(t => {{
    const ep = Math.round((t.error_rate || 0) * 1000) / 10;
    const ec = t.errors === 0 ? 'var(--ok)' : (ep >= 20 ? 'var(--err)' : 'var(--warn)');
    return `<div class="row">
      <span style="font-family:var(--mono);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><strong>${{esc(t.name)}}</strong> <span style="color:var(--muted)">${{esc(t.kind)}}</span></span>
      <div class="track"><div class="fill" style="width:${{((t.calls/maxTC)*100).toFixed(1)}}%;background:${{KIND_COLORS[t.kind]||'var(--accent)'}}"></div></div>
      <div class="val">${{t.calls}} calls · <span style="color:${{ec}}">${{t.errors}} err (${{ep}}%)</span></div>
    </div>`;
  }}).join('') || '<div style="color:var(--muted);font-size:12px">No tool calls indexed.</div>';

  const wList = (R.waste || []).slice(0, 6);
  const wRows = wList.map(w => `<div class="row">
    <span style="font-family:var(--mono);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><strong style="color:${{w.grade==='A'?'var(--ok)':w.grade==='B'?'var(--accent)':'var(--warn)'}}">[${{esc(w.grade)}}]</strong> ${{esc(w.title)}}</span>
    <span style="font-size:11.5px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${{esc(w.top_finding)}}</span>
    <div class="val">${{fmtUsd(w.estimated_cost_usd)}}</div>
  </div>`).join('') || '<div style="color:var(--muted);font-size:12px">No friction hotspots detected.</div>';

  return `<div class="grid-2">
    <div class="card"><div class="card-head"><h2>Tool &amp; MCP Reliability</h2><span class="pill">${{tl.total_calls||0}} calls · ${{Math.round((tl.error_rate||0)*1000)/10}}% err</span></div>${{tRows}}</div>
    <div class="card"><div class="card-head"><h2>Friction &amp; Cost Hotspots</h2><span class="pill">${{wList.length}} session(s)</span></div>${{wRows}}</div>
  </div>`;
}}

document.getElementById('sections').innerHTML = buildProjects() + buildWhatIf() + buildAgentAndModelGrid() + buildHeatmap() + buildToolsAndWaste();

const themeBtn = document.getElementById('btn-theme');
themeBtn.addEventListener('click', () => {{
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  document.documentElement.setAttribute('data-theme', isLight ? 'dark' : 'light');
  themeBtn.textContent = isLight ? 'Light Theme' : 'Dark Theme';
}});
document.getElementById('btn-print').addEventListener('click', () => window.print());
</script>
</body>
</html>
"""
