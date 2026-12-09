"""Editorial-grade zero-dependency Web UI template (live local server & static GitHub Pages demo)."""

from __future__ import annotations

import json
from typing import Any


def render_app_html(*, demo_bundle: dict[str, Any] | None = None) -> str:
    """Render the full interactive session-loom SPA.

    When `demo_bundle` is provided, embeds static sample sessions so the exact
    same UI runs completely offline on GitHub Pages with zero backend.
    """
    embedded = ""
    if demo_bundle is not None:
        safe_json = json.dumps(demo_bundle, ensure_ascii=False).replace("</", "<\\/")
        embedded = f'<script id="loom-demo-bundle" type="application/json">{safe_json}</script>'

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>session-loom — Cross-Agent Coding Session Hub</title>
<style>
:root {{
  --bg: #0c0e12;
  --surface: #13161d;
  --surface-2: #191d27;
  --surface-hover: #202634;
  --border: #252b38;
  --border-strong: #343d50;
  --text: #eceef4;
  --text-2: #b4bccd;
  --muted: #7a8399;
  --accent: #3b82f6;
  --accent-soft: rgba(59, 130, 246, 0.14);
  --ok: #10b981;
  --err: #ef4444;
  --warn: #f59e0b;
  --shadow: 0 12px 32px rgba(0, 0, 0, 0.42);
  --font: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  --mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;
}}
html[data-theme="light"] {{
  --bg: #f6f5f1;
  --surface: #ffffff;
  --surface-2: #f1efe9;
  --surface-hover: #eae6dd;
  --border: #e3dfd5;
  --border-strong: #cfc9bc;
  --text: #181a1f;
  --text-2: #414756;
  --muted: #6f7687;
  --accent: #2563eb;
  --accent-soft: rgba(37, 99, 235, 0.10);
  --shadow: 0 10px 28px rgba(15, 23, 42, 0.10);
}}
* {{ box-sizing: border-box; }}
html, body {{ height: 100%; margin: 0; background: var(--bg); color: var(--text); font: 13.5px/1.55 var(--font); -webkit-font-smoothing: antialiased; }}
button, input, select {{ font: inherit; color: inherit; }}
.app {{ display: grid; grid-template-rows: 54px 1fr; height: 100vh; overflow: hidden; }}

/* Topbar */
.topbar {{
  display: flex; align-items: center; gap: 12px; padding: 0 16px;
  background: var(--surface); border-bottom: 1px solid var(--border);
  z-index: 10;
}}
.brand {{ display: flex; align-items: center; gap: 9px; font-weight: 700; font-size: 14.5px; letter-spacing: -0.02em; white-space: nowrap; cursor: pointer; }}
.brand-mark {{
  width: 24px; height: 24px; border-radius: 6px; display: grid; place-items: center;
  background: var(--text); color: var(--bg); font-family: var(--mono); font-size: 12px; font-weight: 800;
}}
.demo-badge {{
  font-size: 10.5px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase;
  padding: 2px 7px; border-radius: 999px; background: var(--accent-soft); color: var(--accent);
  border: 1px solid rgba(59,130,246,0.3);
}}
.search-wrap {{ position: relative; flex: 1; max-width: 520px; }}
.search-wrap input {{
  width: 100%; background: var(--surface-2); border: 1px solid var(--border);
  border-radius: 8px; padding: 6px 52px 6px 12px; font-size: 13px; outline: none;
  transition: border-color .15s;
}}
.search-wrap input:focus {{ border-color: var(--accent); }}
.kbd-hint {{
  position: absolute; right: 8px; top: 50%; transform: translateY(-50%);
  font-family: var(--mono); font-size: 11px; color: var(--muted);
  border: 1px solid var(--border); border-radius: 4px; padding: 1px 5px; pointer-events: none;
}}
.top-actions {{ display: flex; align-items: center; gap: 6px; margin-left: auto; }}
.btn {{
  display: inline-flex; align-items: center; gap: 6px;
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text);
  border-radius: 7px; padding: 5px 10px; font-size: 12px; font-weight: 600;
  cursor: pointer; white-space: nowrap; transition: border-color .12s, background .12s;
}}
.btn:hover {{ border-color: var(--border-strong); background: var(--surface-hover); }}
.btn.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
.btn.primary:hover {{ filter: brightness(1.08); }}
.btn.active {{ border-color: var(--accent); color: var(--accent); background: var(--accent-soft); }}

/* Workspace Grid */
.workspace {{ display: grid; grid-template-columns: 356px 1fr; min-height: 0; }}
.sidebar {{
  display: flex; flex-direction: column; min-height: 0;
  background: var(--surface); border-right: 1px solid var(--border);
}}
.agent-chips {{
  display: flex; gap: 5px; flex-wrap: wrap; padding: 10px 12px;
  border-bottom: 1px solid var(--border);
}}
.chip {{
  font-size: 11px; font-weight: 600; padding: 3px 8px; border-radius: 999px;
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text-2);
  cursor: pointer; display: inline-flex; align-items: center; gap: 5px;
}}
.chip .dot {{ width: 7px; height: 7px; border-radius: 50%; }}
.chip.active {{ border-color: var(--accent); color: var(--text); background: var(--accent-soft); }}
.list-meta {{
  display: flex; justify-content: space-between; align-items: center;
  padding: 6px 12px; font-size: 11px; color: var(--muted); border-bottom: 1px solid var(--border);
}}
.session-list {{ flex: 1; overflow-y: auto; padding: 6px; }}
.s-item {{
  padding: 10px 10px; border-radius: 9px; cursor: pointer; margin-bottom: 3px;
  border: 1px solid transparent; transition: background .1s, border-color .1s;
}}
.s-item:hover {{ background: var(--surface-2); }}
.s-item.active {{ background: var(--surface-2); border-color: var(--accent); }}
.s-row1 {{ display: flex; align-items: center; gap: 6px; margin-bottom: 4px; }}
.agent-tag {{
  font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em;
  padding: 1px 6px; border-radius: 4px; color: #fff;
}}
.s-proj {{ font-family: var(--mono); font-size: 11px; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }}
.s-time {{ font-family: var(--mono); font-size: 10.5px; color: var(--muted); }}
.s-title {{ font-size: 13px; font-weight: 600; color: var(--text); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; line-height: 1.35; }}
.s-stats {{ display: flex; gap: 10px; margin-top: 5px; font-family: var(--mono); font-size: 11px; color: var(--muted); font-variant-numeric: tabular-nums; }}
.s-err {{ color: var(--err); font-weight: 700; }}
.hit-snippet {{
  margin-top: 5px; font-size: 11.5px; color: var(--text-2); line-height: 1.4;
  background: var(--bg); border: 1px solid var(--border); border-radius: 6px; padding: 5px 7px;
}}
.hit-snippet mark {{ background: rgba(245, 158, 11, 0.28); color: var(--text); padding: 0 2px; border-radius: 3px; }}

/* Main Pane */
.main {{ overflow-y: auto; padding: 20px 26px 56px; min-height: 0; }}
.detail-head {{ border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 16px; }}
.detail-top {{ display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; flex-wrap: wrap; }}
.detail-title {{ margin: 6px 0 4px; font-size: 20px; font-weight: 700; letter-spacing: -0.02em; line-height: 1.3; }}
.detail-sub {{ font-family: var(--mono); font-size: 11.5px; color: var(--muted); display: flex; gap: 10px; flex-wrap: wrap; }}
.kpi-grid {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(132px, 1fr));
  gap: 8px; margin: 14px 0;
}}
.kpi {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 9px; padding: 9px 11px;
}}
.kpi .k {{ font-size: 10.5px; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }}
.kpi .v {{ font-size: 17px; font-weight: 700; font-family: var(--mono); font-variant-numeric: tabular-nums; margin-top: 2px; }}

/* Waterfall Sparkline */
.chart-card {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
  padding: 10px 14px; margin-bottom: 14px;
}}
.chart-head {{ display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); margin-bottom: 6px; }}
.chart-svg {{ width: 100%; height: 68px; display: block; }}

/* Filter bar inside detail */
.detail-bar {{ display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }}
.tab-btn {{
  padding: 4px 10px; border-radius: 6px; border: 1px solid var(--border);
  background: var(--surface); color: var(--text-2); font-size: 12px; font-weight: 600; cursor: pointer;
}}
.tab-btn.active {{ border-color: var(--accent); color: var(--accent); background: var(--accent-soft); }}
.files-strip {{
  display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 14px;
}}
.file-pill {{
  font-family: var(--mono); font-size: 11px; padding: 2px 8px; border-radius: 5px;
  background: var(--surface); border: 1px solid var(--border); color: var(--text-2);
}}
.file-pill.edited {{ border-color: rgba(16,185,129,0.45); color: var(--ok); }}

/* Turns */
.turn {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
  padding: 13px 15px; margin-bottom: 10px;
}}
.turn.user {{ border-left: 3px solid var(--accent); }}
.turn.assistant {{ border-left: 3px solid var(--ok); }}
.turn.highlighted {{ box-shadow: 0 0 0 2px var(--warn); }}
.turn-head {{ display: flex; justify-content: space-between; align-items: center; font-size: 11.5px; color: var(--muted); margin-bottom: 7px; font-family: var(--mono); }}
.turn-role {{ font-weight: 700; text-transform: uppercase; color: var(--text); letter-spacing: .04em; }}
.turn-body {{ margin: 0; white-space: pre-wrap; word-break: break-word; font-family: inherit; color: var(--text); }}
details.think {{
  margin-top: 9px; background: var(--surface-2); border: 1px solid var(--border);
  border-radius: 7px; padding: 6px 10px;
}}
details.think summary {{ cursor: pointer; font-size: 11.5px; font-weight: 600; color: var(--muted); }}
details.think pre {{ margin: 6px 0 0; white-space: pre-wrap; word-break: break-word; font-size: 12px; color: var(--text-2); font-family: var(--mono); }}
.tc-list {{ display: flex; flex-direction: column; gap: 6px; margin-top: 9px; }}
.tc {{
  background: var(--bg); border: 1px solid var(--border); border-radius: 7px;
  padding: 7px 10px; font-family: var(--mono); font-size: 12px;
}}
.tc.err {{ border-color: rgba(239,68,68,0.55); background: rgba(239,68,68,0.06); }}
.tc-top {{ display: flex; align-items: center; gap: 8px; }}
.tc-kind {{
  font-size: 9.5px; font-weight: 700; text-transform: uppercase; padding: 1px 5px;
  border-radius: 4px; background: var(--surface-2); color: var(--muted); border: 1px solid var(--border);
}}
.tc-name {{ font-weight: 700; color: var(--accent); }}
.tc-arg {{ color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }}
.tc-out {{
  margin-top: 6px; padding-top: 6px; border-top: 1px dashed var(--border);
  color: var(--text-2); white-space: pre-wrap; word-break: break-word; max-height: 150px; overflow: auto;
}}

/* Analytics Dashboard */
.analytics-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 14px; margin-top: 14px; }}
.card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
.card h3 {{ margin: 0 0 10px; font-size: 13px; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }}
.bar-row {{ display: grid; grid-template-columns: 112px 1fr 78px; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 12px; }}
.bar-track {{ height: 8px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }}
.bar-fill {{ height: 100%; border-radius: 999px; }}
.bar-val {{ font-family: var(--mono); text-align: right; color: var(--text-2); font-size: 11.5px; font-variant-numeric: tabular-nums; }}

/* Modal */
.modal-backdrop {{
  position: fixed; inset: 0; background: rgba(0,0,0,0.62); display: none;
  place-items: center; z-index: 50; padding: 20px;
}}
.modal-backdrop.open {{ display: grid; }}
.modal {{
  width: min(820px, 100%); max-height: 86vh; display: flex; flex-direction: column;
  background: var(--surface); border: 1px solid var(--border-strong); border-radius: 12px;
  box-shadow: var(--shadow); overflow: hidden;
}}
.modal-head {{ display: flex; align-items: center; justify-content: space-between; padding: 12px 16px; border-bottom: 1px solid var(--border); }}
.modal-controls {{ display: flex; gap: 8px; align-items: center; padding: 10px 16px; border-bottom: 1px solid var(--border); background: var(--surface-2); flex-wrap: wrap; }}
.modal-body {{ padding: 14px 16px; overflow: auto; flex: 1; }}
.modal-body pre {{ margin: 0; white-space: pre-wrap; word-break: break-word; font-family: var(--mono); font-size: 12px; line-height: 1.55; }}

.empty {{ text-align: center; padding: 64px 20px; color: var(--muted); }}
@media (max-width: 860px) {{
  .workspace {{ grid-template-columns: 1fr; }}
  .sidebar {{ max-height: 42vh; border-right: 0; border-bottom: 1px solid var(--border); }}
}}
</style>
</head>
<body>
<div class="app">
  <header class="topbar">
    <div class="brand" id="brand-home">
      <div class="brand-mark">SL</div>
      <span>session-loom</span>
      <span class="demo-badge" id="mode-badge" style="display:none">Live Demo</span>
    </div>
    <div class="search-wrap">
      <input id="global-search" type="search" placeholder="Search across all agents, files, errors, or CJK keywords…" autocomplete="off" />
      <span class="kbd-hint">/</span>
    </div>
    <div class="top-actions">
      <button class="btn" id="btn-stats">Analytics</button>
      <button class="btn" id="btn-sync">Sync</button>
      <button class="btn" id="btn-theme" title="Toggle theme (t)">Theme</button>
    </div>
  </header>

  <div class="workspace">
    <aside class="sidebar">
      <div class="agent-chips" id="agent-chips"></div>
      <div class="list-meta">
        <span id="list-count">Loading…</span>
        <span style="font-family:var(--mono)">j/k · h · e</span>
      </div>
      <div class="session-list" id="session-list"></div>
    </aside>
    <main class="main" id="main-pane">
      <div class="empty">Select a session to inspect its timeline, token waterfall, tool trace, or generate a cross-agent handoff.</div>
    </main>
  </div>
</div>

<div class="modal-backdrop" id="handoff-modal">
  <div class="modal">
    <div class="modal-head">
      <strong>Cross-Agent Handoff Brief (Auto-Redacted)</strong>
      <div style="display:flex;gap:8px">
        <button class="btn primary" id="btn-copy-handoff">Copy to Clipboard</button>
        <button class="btn" id="btn-close-modal">Close</button>
      </div>
    </div>
    <div class="modal-controls">
      <label style="font-size:12px;color:var(--muted)">Format:
        <select id="ho-fmt" class="btn" style="padding:3px 8px">
          <option value="markdown">Markdown</option>
          <option value="xml">XML</option>
          <option value="json">JSON</option>
        </select>
      </label>
      <label style="font-size:12px;color:var(--muted)">Budget:
        <input id="ho-budget" type="range" min="600" max="4000" step="200" value="1800" />
        <span id="ho-budget-val" style="font-family:var(--mono)">1800 tok</span>
      </label>
    </div>
    <div class="modal-body"><pre id="handoff-text"></pre></div>
  </div>
</div>

{embedded}
<script>
const AGENT_COLORS = {{
  claude: '#d97757',
  codex: '#10a37f',
  cursor: '#22c55e',
  antigravity: '#3b82f6',
  gemini: '#f59e0b',
  cline: '#14b8a6',
  opencode: '#06b6d4',
  aider: '#eab308',
  pi: '#e11d48',
  hermes: '#6366f1',
}};

const demoEl = document.getElementById('loom-demo-bundle');
const DEMO = demoEl ? JSON.parse(demoEl.textContent) : null;
if (DEMO) {{
  document.getElementById('mode-badge').style.display = 'inline-block';
  document.getElementById('btn-sync').style.display = 'none';
}}

const state = {{
  sessions: [],
  hits: null,
  stats: null,
  agentFilter: '',
  query: '',
  selectedId: null,
  selectedSession: null,
  highlightTurn: null,
  turnFilter: 'all',
  view: 'session', // 'session' | 'analytics'
}};

const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));
const fmtTok = n => n >= 1e6 ? (n/1e6).toFixed(2)+'M' : n >= 1e3 ? (n/1e3).toFixed(1)+'K' : String(n||0);
const fmtDate = s => s ? s.slice(0, 16).replace('T', ' ') : '';
const agentColor = a => AGENT_COLORS[a] || '#64748b';

function highlightSnippet(raw) {{
  return esc(raw).replace(/\\[\\[([^\\]]+)\\]\\]/g, '<mark>$1</mark>');
}}

async function apiGet(path) {{
  if (DEMO) return demoApi(path);
  const res = await fetch(path);
  if (!res.ok) throw new Error('HTTP ' + res.status);
  return res.json();
}}

function demoApi(path) {{
  const u = new URL(path, 'http://local');
  if (u.pathname === '/api/stats') return DEMO.stats;
  if (u.pathname === '/api/sessions') {{
    const ag = u.searchParams.get('agent') || '';
    return DEMO.sessions
      .filter(s => !ag || s.agent === ag)
      .map(({{turns, commands_run, ...summary}}) => summary);
  }}
  if (u.pathname === '/api/search') {{
    const q = (u.searchParams.get('q') || '').trim().toLowerCase();
    const ag = u.searchParams.get('agent') || '';
    const hits = [];
    for (const s of DEMO.sessions) {{
      if (ag && s.agent !== ag) continue;
      for (const t of s.turns) {{
        const blob = [t.text, ...(t.tool_calls||[]).map(c => c.name+' '+c.arguments_preview+' '+c.output_preview)].join(' ');
        const idx = blob.toLowerCase().indexOf(q);
        if (idx >= 0) {{
          const start = Math.max(0, idx - 65);
          const end = Math.min(blob.length, idx + q.length + 75);
          const piece = blob.slice(start, end);
          const rel = idx - start;
          const snip = (start > 0 ? '… ' : '') + piece.slice(0, rel) + '[[' + piece.slice(rel, rel + q.length) + ']]' + piece.slice(rel + q.length) + (end < blob.length ? ' …' : '');
          hits.push({{
            session_id: s.id, agent: s.agent, title: s.title, project: s.project,
            model: s.model, updated_at: s.updated_at, turn_index: t.index, role: t.role, snippet: snip
          }});
          break;
        }}
      }}
    }}
    return hits;
  }}
  const m = u.pathname.match(/^\\/api\\/sessions\\/([^/]+)(\\/handoff)?$/);
  if (m) {{
    const sid = decodeURIComponent(m[1]);
    const sess = DEMO.sessions.find(s => s.id === sid);
    if (!sess) throw new Error('Not found');
    if (m[2] === '/handoff') {{
      const fmt = u.searchParams.get('format') || 'markdown';
      const budget = Number(u.searchParams.get('budget') || 1800);
      const raw = (DEMO.handoffs[sid] && DEMO.handoffs[sid][fmt]) || DEMO.handoffs[sid]?.markdown || '';
      const maxChars = Math.max(400, Math.floor(budget * 3.6));
      return {{ handoff: raw.length > maxChars ? raw.slice(0, maxChars - 14) + '\\n… [truncated]' : raw }};
    }}
    return sess;
  }}
  throw new Error('Unknown demo path: ' + path);
}}

function renderChips() {{
  const counts = {{}};
  for (const s of state.sessions) counts[s.agent] = (counts[s.agent] || 0) + 1;
  const agents = Object.keys(AGENT_COLORS).filter(a => counts[a] || state.agentFilter === a);
  const el = document.getElementById('agent-chips');
  el.innerHTML = [
    `<button class="chip ${{!state.agentFilter ? 'active' : ''}}" data-agent="">All (${{state.sessions.length}})</button>`,
    ...agents.map(a => `<button class="chip ${{state.agentFilter === a ? 'active' : ''}}" data-agent="${{a}}"><span class="dot" style="background:${{agentColor(a)}}"></span>${{a}} (${{counts[a]||0}})</button>`)
  ].join('');
  el.querySelectorAll('.chip').forEach(btn => btn.addEventListener('click', async () => {{
    state.agentFilter = btn.dataset.agent;
    await refreshList();
  }}));
}}

function renderList() {{
  const listEl = document.getElementById('session-list');
  const countEl = document.getElementById('list-count');
  if (state.hits !== null) {{
    countEl.textContent = `${{state.hits.length}} search hit(s)`;
    if (!state.hits.length) {{
      listEl.innerHTML = '<div class="empty" style="padding:28px">No matching turns.</div>';
      return;
    }}
    listEl.innerHTML = state.hits.map(h => `
      <div class="s-item ${{state.selectedId === h.session_id ? 'active' : ''}}" data-id="${{esc(h.session_id)}}" data-turn="${{h.turn_index}}">
        <div class="s-row1">
          <span class="agent-tag" style="background:${{agentColor(h.agent)}}">${{esc(h.agent)}}</span>
          <span class="s-proj">${{esc(h.project)}}</span>
          <span class="s-time">#${{h.turn_index + 1}}</span>
        </div>
        <div class="s-title">${{esc(h.title)}}</div>
        <div class="hit-snippet">${{highlightSnippet(h.snippet)}}</div>
      </div>`).join('');
  }} else {{
    const visible = state.sessions.filter(s => !state.agentFilter || s.agent === state.agentFilter);
    countEl.textContent = `${{visible.length}} session(s)`;
    if (!visible.length) {{
      listEl.innerHTML = '<div class="empty" style="padding:28px">No sessions found.</div>';
      return;
    }}
    listEl.innerHTML = visible.map(s => `
      <div class="s-item ${{state.selectedId === s.id ? 'active' : ''}}" data-id="${{esc(s.id)}}">
        <div class="s-row1">
          <span class="agent-tag" style="background:${{agentColor(s.agent)}}">${{esc(s.agent)}}</span>
          <span class="s-proj">${{esc(s.project)}}</span>
          <span class="s-time">${{fmtDate(s.updated_at)}}</span>
        </div>
        <div class="s-title">${{esc(s.title)}}</div>
        <div class="s-stats">
          <span>${{s.turn_count}}t</span>
          <span>${{s.tool_call_count}} tools</span>
          <span>${{fmtTok(s.usage.total_tokens)}} tok</span>
          <span>$${{(s.estimated_cost_usd||0).toFixed(2)}}</span>
          ${{s.error_count ? `<span class="s-err">${{s.error_count}} err</span>` : ''}}
        </div>
      </div>`).join('');
  }}
  listEl.querySelectorAll('.s-item').forEach(node => node.addEventListener('click', () => {{
    const turnIdx = node.dataset.turn !== undefined ? Number(node.dataset.turn) : null;
    selectSession(node.dataset.id, turnIdx);
  }}));
}}

function renderTokenWaterfall(turns) {{
  const pts = turns.map(t => ({{
    idx: t.index,
    total: (t.usage && t.usage.total_tokens) || 0,
    cached: (t.usage && t.usage.cache_read_tokens) || 0,
  }}));
  const maxVal = Math.max(1, ...pts.map(p => p.total));
  if (maxVal <= 1) return '';
  const w = Math.max(300, pts.length * 14);
  const bw = Math.max(4, Math.min(18, (w / Math.max(1, pts.length)) - 3));
  const bars = pts.map((p, i) => {{
    const x = i * (w / pts.length);
    const hTot = Math.max(2, (p.total / maxVal) * 58);
    const hCache = Math.max(0, (p.cached / maxVal) * 58);
    return `
      <g>
        <title>Turn #${{p.idx+1}}: ${{fmtTok(p.total)}} tok (${{fmtTok(p.cached)}} cache read)</title>
        <rect x="${{x.toFixed(1)}}" y="${{(62 - hTot).toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{hTot.toFixed(1)}}" rx="2" fill="#3b82f6" opacity="0.85" />
        ${{hCache > 0 ? `<rect x="${{x.toFixed(1)}}" y="${{(62 - hCache).toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{hCache.toFixed(1)}}" rx="2" fill="#10b981" opacity="0.9" />` : ''}}
      </g>`;
  }}).join('');
  return `
    <div class="chart-card">
      <div class="chart-head">
        <span>Turn-by-Turn Token & Cache Waterfall (Peak: ${{fmtTok(maxVal)}})</span>
        <span><span style="color:#3b82f6">■</span> Total &nbsp;<span style="color:#10b981">■</span> Cache Read</span>
      </div>
      <svg class="chart-svg" viewBox="0 0 ${{w}} 66" preserveAspectRatio="none">${{bars}}</svg>
    </div>`;
}}

function renderSessionDetail() {{
  const pane = document.getElementById('main-pane');
  const s = state.selectedSession;
  if (!s) {{
    pane.innerHTML = '<div class="empty">Select a session from the left rail.</div>';
    return;
  }}
  const filesHtml = [
    ...(s.files_edited || []).map(f => `<span class="file-pill edited">✎ ${{esc(f)}}</span>`),
    ...(s.files_read || []).filter(f => !(s.files_edited||[]).includes(f)).slice(0, 8).map(f => `<span class="file-pill">◦ ${{esc(f)}}</span>`),
  ].join('');

  const filteredTurns = (s.turns || []).filter(t => {{
    if (state.turnFilter === 'user') return t.role === 'user';
    if (state.turnFilter === 'tools') return (t.tool_calls || []).length > 0;
    if (state.turnFilter === 'errors') return (t.tool_calls || []).some(tc => tc.is_error);
    return true;
  }});

  const turnsHtml = filteredTurns.map(t => {{
    const toolsHtml = (t.tool_calls || []).map(tc => `
      <div class="tc ${{tc.is_error ? 'err' : ''}}">
        <div class="tc-top">
          <span class="tc-kind">${{esc(tc.kind)}}</span>
          <span class="tc-name">${{esc(tc.name)}}</span>
          <span class="tc-arg" title="${{esc(tc.arguments_preview)}}">${{esc(tc.arguments_preview)}}</span>
          ${{tc.is_error ? '<span style="color:var(--err);font-weight:700">ERR</span>' : ''}}
        </div>
        ${{tc.output_preview ? `<div class="tc-out">${{esc(tc.output_preview)}}</div>` : ''}}
      </div>`).join('');
    const thinkHtml = t.thinking ? `<details class="think"><summary>Reasoning / Thinking (${{t.thinking.length}} chars)</summary><pre>${{esc(t.thinking)}}</pre></details>` : '';
    const tokStr = t.usage && t.usage.total_tokens ? `${{fmtTok(t.usage.total_tokens)}} tok` : '';
    const hl = state.highlightTurn === t.index ? 'highlighted' : '';
    return `
      <article class="turn ${{esc(t.role)}} ${{hl}}" id="turn-${{t.index}}">
        <div class="turn-head">
          <span class="turn-role">#${{t.index + 1}} · ${{esc(t.role)}}</span>
          <span>${{[t.model, tokStr, fmtDate(t.timestamp)].filter(Boolean).map(esc).join(' · ')}}</span>
        </div>
        ${{t.text ? `<pre class="turn-body">${{esc(t.text)}}</pre>` : ''}}
        ${{thinkHtml}}
        ${{toolsHtml ? `<div class="tc-list">${{toolsHtml}}</div>` : ''}}
      </article>`;
  }}).join('');

  pane.innerHTML = `
    <div class="detail-head">
      <div class="detail-top">
        <div>
          <span class="agent-tag" style="background:${{agentColor(s.agent)}}">${{esc(s.agent)}}</span>
          <span style="font-family:var(--mono);font-size:11.5px;color:var(--muted);margin-left:8px">${{esc(s.id)}}</span>
          <h1 class="detail-title">${{esc(s.title)}}</h1>
          <div class="detail-sub">
            <span>Project: <strong>${{esc(s.project)}}</strong></span>
            ${{s.git_branch ? `<span>Branch: <strong>${{esc(s.git_branch)}}</strong></span>` : ''}}
            ${{s.model ? `<span>Model: <strong>${{esc(s.model)}}</strong></span>` : ''}}
            ${{s.cwd ? `<span>CWD: ${{esc(s.cwd)}}</span>` : ''}}
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn primary" id="btn-open-handoff">Handoff Brief (h)</button>
          <button class="btn" id="btn-export-html">Export Redacted HTML (e)</button>
        </div>
      </div>
      <div class="kpi-grid">
        <div class="kpi"><div class="k">Turns</div><div class="v">${{s.turn_count}}</div></div>
        <div class="kpi"><div class="k">Tool Calls</div><div class="v">${{s.tool_call_count}}</div></div>
        <div class="kpi"><div class="k">Total Tokens</div><div class="v">${{fmtTok(s.usage.total_tokens)}}</div></div>
        <div class="kpi"><div class="k">Cache Hit</div><div class="v">${{Math.round((s.usage.cache_hit_ratio||0)*100)}}%</div></div>
        <div class="kpi"><div class="k">Est. API Cost</div><div class="v">$${{(s.estimated_cost_usd||0).toFixed(3)}}</div></div>
        ${{s.diagnostics ? `<div class="kpi"><div class="k">Efficiency</div><div class="v" style="color:${{s.diagnostics.grade==='A'?'var(--ok)':s.diagnostics.grade==='B'?'var(--accent)':'var(--warn)'}}">${{esc(s.diagnostics.grade)}} · ${{s.diagnostics.score}}</div></div>` : ''}}
      </div>
      ${{s.diagnostics && s.diagnostics.findings && s.diagnostics.findings.length ? `<div class="chart-card" style="border-color:rgba(245,158,11,0.45)"><div class="chart-head"><span style="color:var(--warn);font-weight:700">Friction Radar (${{s.diagnostics.findings.length}} finding${{s.diagnostics.findings.length>1?'s':''}})</span><span>Grade ${{esc(s.diagnostics.grade)}} (${{s.diagnostics.score}}/100)</span></div>${{s.diagnostics.findings.map(f => `<div style="font-size:12px;margin-top:4px"><strong style="color:${{f.severity==='high'?'var(--err)':'var(--warn)'}}">${{esc(f.title)}}</strong> — <span style="color:var(--text-2)">${{esc(f.detail)}}</span></div>`).join('')}}</div>` : ''}}
      ${{renderTokenWaterfall(s.turns || [])}}
      ${{filesHtml ? `<div class="files-strip">${{filesHtml}}</div>` : ''}}
      <div class="detail-bar">
        <button class="tab-btn ${{state.turnFilter==='all'?'active':''}}" data-tf="all">All Turns (${{s.turn_count}})</button>
        <button class="tab-btn ${{state.turnFilter==='user'?'active':''}}" data-tf="user">User Prompts</button>
        <button class="tab-btn ${{state.turnFilter==='tools'?'active':''}}" data-tf="tools">With Tools</button>
        <button class="tab-btn ${{state.turnFilter==='errors'?'active':''}}" data-tf="errors">Errors (${{s.error_count}})</button>
      </div>
    </div>
    <div>${{turnsHtml || '<div class="empty">No turns match this filter.</div>'}}</div>
  `;

  pane.querySelectorAll('.tab-btn').forEach(b => b.addEventListener('click', () => {{
    state.turnFilter = b.dataset.tf;
    renderSessionDetail();
  }}));
  document.getElementById('btn-open-handoff').addEventListener('click', openHandoffModal);
  document.getElementById('btn-export-html').addEventListener('click', downloadReplayHtml);

  if (state.highlightTurn !== null) {{
    const target = document.getElementById('turn-' + state.highlightTurn);
    if (target) target.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
  }}
}}

async function renderAnalytics() {{
  state.view = 'analytics';
  document.getElementById('btn-stats').classList.add('active');
  const data = await apiGet('/api/stats');
  state.stats = data;
  const pane = document.getElementById('main-pane');
  const maxAg = Math.max(1, ...(data.by_agent||[]).map(a => a.sessions));
  const maxPr = Math.max(1, ...(data.by_project||[]).map(p => p.sessions));
  const maxFile = Math.max(1, ...(data.top_edited_files||[]).map(f => f.sessions));

  pane.innerHTML = `
    <div class="detail-head">
      <h1 class="detail-title">Cross-Agent Workspace Analytics</h1>
      <div class="detail-sub">Unified local telemetry across Claude Code, Codex, Antigravity, Gemini CLI, Pi, Hermes & OpenCode.</div>
      <div class="kpi-grid">
        <div class="kpi"><div class="k">Sessions</div><div class="v">${{data.total_sessions}}</div></div>
        <div class="kpi"><div class="k">Total Turns</div><div class="v">${{fmtTok(data.total_turns)}}</div></div>
        <div class="kpi"><div class="k">Tool Calls</div><div class="v">${{fmtTok(data.total_tool_calls)}}</div></div>
        <div class="kpi"><div class="k">Total Tokens</div><div class="v">${{fmtTok(data.usage.total_tokens)}}</div></div>
        <div class="kpi"><div class="k">Cache Hit</div><div class="v">${{Math.round((data.usage.cache_hit_ratio||0)*100)}}%</div></div>
        <div class="kpi"><div class="k">Est. API Cost</div><div class="v">$${{(data.estimated_cost_usd||0).toFixed(2)}}</div></div>
      </div>
    </div>
    <div class="analytics-grid">
      <div class="card">
        <h3>By Agent</h3>
        ${{(data.by_agent||[]).map(a => `
          <div class="bar-row">
            <span><strong style="color:${{agentColor(a.agent)}}">${{esc(a.agent)}}</strong></span>
            <div class="bar-track"><div class="bar-fill" style="width:${{(a.sessions/maxAg*100).toFixed(1)}}%;background:${{agentColor(a.agent)}}"></div></div>
            <span class="bar-val">${{a.sessions}} · $${{a.estimated_cost_usd.toFixed(1)}}</span>
          </div>`).join('')}}
      </div>
      <div class="card">
        <h3>Top Projects (Multi-Agent)</h3>
        ${{(data.by_project||[]).slice(0, 8).map(p => `
          <div class="bar-row">
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${{esc(p.project)}} (${{p.agents.join(', ')}})">${{esc(p.project)}}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${{(p.sessions/maxPr*100).toFixed(1)}}%;background:var(--accent)"></div></div>
            <span class="bar-val">${{p.sessions}} · ${{p.agents.length}}ag</span>
          </div>`).join('')}}
      </div>
      <div class="card">
        <h3>Most Edited Files</h3>
        ${{(data.top_edited_files||[]).slice(0, 8).map(f => `
          <div class="bar-row">
            <span style="font-family:var(--mono);font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${{esc(f.file)}}">${{esc(f.file.split('/').slice(-2).join('/'))}}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${{(f.sessions/maxFile*100).toFixed(1)}}%;background:var(--ok)"></div></div>
            <span class="bar-val">${{f.sessions}} sess</span>
          </div>`).join('') || '<span style="color:var(--muted)">No edited file records yet.</span>'}}
      </div>
    </div>`;
}}

async function selectSession(id, highlightTurn = null) {{
  state.view = 'session';
  document.getElementById('btn-stats').classList.remove('active');
  state.selectedId = id;
  state.highlightTurn = highlightTurn;
  state.turnFilter = 'all';
  renderList();
  state.selectedSession = await apiGet('/api/sessions/' + encodeURIComponent(id));
  renderSessionDetail();
}}

async function openHandoffModal() {{
  if (!state.selectedId) return;
  document.getElementById('handoff-modal').classList.add('open');
  await refreshHandoff();
}}

async function refreshHandoff() {{
  const fmt = document.getElementById('ho-fmt').value;
  const budget = document.getElementById('ho-budget').value;
  document.getElementById('ho-budget-val').textContent = budget + ' tok';
  const res = await apiGet(`/api/sessions/${{encodeURIComponent(state.selectedId)}}/handoff?format=${{fmt}}&budget=${{budget}}`);
  document.getElementById('handoff-text').textContent = res.handoff || '';
}}

function downloadReplayHtml() {{
  if (!state.selectedId) return;
  if (DEMO) {{
    const blob = new Blob([JSON.stringify(state.selectedSession, null, 2)], {{ type: 'application/json' }});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = state.selectedId.replace(/[:/]/g, '_') + '.json';
    a.click();
    return;
  }}
  window.location.href = `/api/sessions/${{encodeURIComponent(state.selectedId)}}/export`;
}}

async function refreshList() {{
  const q = state.query.trim();
  if (q) {{
    const params = new URLSearchParams({{ q }});
    if (state.agentFilter) params.set('agent', state.agentFilter);
    state.hits = await apiGet('/api/search?' + params.toString());
  }} else {{
    state.hits = null;
  }}
  renderChips();
  renderList();
}}

async function boot() {{
  state.sessions = await apiGet('/api/sessions?limit=200');
  renderChips();
  renderList();
  if (state.sessions.length) {{
    await selectSession(state.sessions[0].id);
  }}
}}

let searchTimer = null;
document.getElementById('global-search').addEventListener('input', e => {{
  state.query = e.target.value;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(refreshList, 140);
}});
document.getElementById('btn-stats').addEventListener('click', renderAnalytics);
document.getElementById('brand-home').addEventListener('click', () => {{
  if (state.selectedId) selectSession(state.selectedId);
}});
document.getElementById('btn-theme').addEventListener('click', () => {{
  const cur = document.documentElement.getAttribute('data-theme');
  document.documentElement.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
}});
document.getElementById('btn-sync').addEventListener('click', async e => {{
  if (DEMO) return;
  e.target.textContent = 'Syncing…';
  await fetch('/api/sync', {{ method: 'POST' }});
  state.sessions = await apiGet('/api/sessions?limit=200');
  await refreshList();
  e.target.textContent = 'Synced ✓';
  setTimeout(() => e.target.textContent = 'Sync', 1400);
}});
document.getElementById('btn-close-modal').addEventListener('click', () => {{
  document.getElementById('handoff-modal').classList.remove('open');
}});
document.getElementById('handoff-modal').addEventListener('click', e => {{
  if (e.target.id === 'handoff-modal') e.target.classList.remove('open');
}});
document.getElementById('ho-fmt').addEventListener('change', refreshHandoff);
document.getElementById('ho-budget').addEventListener('input', refreshHandoff);
document.getElementById('btn-copy-handoff').addEventListener('click', async e => {{
  await navigator.clipboard.writeText(document.getElementById('handoff-text').textContent);
  e.target.textContent = 'Copied ✓';
  setTimeout(() => e.target.textContent = 'Copy to Clipboard', 1600);
}});

document.addEventListener('keydown', e => {{
  const inInput = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName);
  if (e.key === '/' && !inInput) {{
    e.preventDefault();
    document.getElementById('global-search').focus();
    return;
  }}
  if (e.key === 'Escape') {{
    document.getElementById('handoff-modal').classList.remove('open');
    if (inInput) document.activeElement.blur();
    return;
  }}
  if (inInput) return;
  if (e.key === 't') {{
    document.getElementById('btn-theme').click();
  }} else if (e.key === 'h') {{
    openHandoffModal();
  }} else if (e.key === 'e') {{
    downloadReplayHtml();
  }} else if (e.key === 'j' || e.key === 'k') {{
    const items = Array.from(document.querySelectorAll('.s-item'));
    if (!items.length) return;
    const idx = items.findIndex(n => n.dataset.id === state.selectedId);
    const next = e.key === 'j' ? Math.min(items.length - 1, idx + 1) : Math.max(0, idx - 1);
    items[next].click();
    items[next].scrollIntoView({{ block: 'nearest' }});
  }}
}});

boot();
</script>
</body>
</html>
"""
