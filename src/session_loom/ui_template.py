"""Hallmark-crafted zero-dependency Web UI (live localhost workbench & static GitHub Pages demo)."""

from __future__ import annotations

import json
from typing import Any


def render_app_html(*, demo_bundle: dict[str, Any] | None = None) -> str:
    """Render the interactive session-loom SPA.

    When `demo_bundle` is provided, embeds static sample sessions so the exact
    same UI runs offline on GitHub Pages with File Blame, AGENTS.md Distiller,
    Cross-Agent Handoff, Friction Radar, and CJK/FTS5 search.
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
<title>session-loom — git blame tells you WHO; session-loom tells you WHY</title>
<meta name="description" content="Zero-dependency local archive, 30-day Claude purge shield, cross-agent file blame, PR Why notes, AGENTS.md distiller, shareable SVG card &amp; MCP server across 12 AI coding agents." />
<meta property="og:type" content="website" />
<meta property="og:title" content="session-loom — Cross-Agent AI Coding Session Hub" />
<meta property="og:description" content="git blame tells you WHO; session-loom tells you WHY — across all 12 of your AI coding agents. Try the live interactive demo in your browser." />
<meta property="og:image" content="https://lostxiaoq.github.io/session-loom/screenshot-workbench.png" />
<meta property="og:url" content="https://lostxiaoq.github.io/session-loom/" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="session-loom — Cross-Agent AI Coding Session Hub" />
<meta name="twitter:description" content="Permanent local archive, 30-day Claude purge shield, cross-agent file blame, PR notes &amp; AGENTS.md distiller across 12 AI coding agents." />
<meta name="twitter:image" content="https://lostxiaoq.github.io/session-loom/screenshot-workbench.png" />
<style>
/* Hallmark · pre-emit critique: P5 H5 E5 S5 R5 V5 */
:root {{
  --bg: #0b0d11;
  --surface: #12151c;
  --surface-2: #181c26;
  --surface-hover: #1f2533;
  --border: #232937;
  --border-strong: #353f54;
  --text: #eef0f6;
  --text-2: #b2bacb;
  --muted: #788298;
  --accent: #3b82f6;
  --accent-soft: rgba(59, 130, 246, 0.14);
  --focus-ring: rgba(59, 130, 246, 0.55);
  --ok: #10b981;
  --ok-soft: rgba(16, 185, 129, 0.12);
  --err: #ef4444;
  --err-soft: rgba(239, 68, 68, 0.10);
  --warn: #f59e0b;
  --warn-soft: rgba(245, 158, 11, 0.12);
  --shadow: 0 14px 36px rgba(0, 0, 0, 0.48);
  --font: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  --mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;
}}
html[data-theme="light"] {{
  --bg: #f6f4ef;
  --surface: #ffffff;
  --surface-2: #f1eee7;
  --surface-hover: #e8e3d9;
  --border: #e1dcd1;
  --border-strong: #cbc4b6;
  --text: #17191e;
  --text-2: #414756;
  --muted: #6c7384;
  --accent: #2563eb;
  --accent-soft: rgba(37, 99, 235, 0.10);
  --focus-ring: rgba(37, 99, 235, 0.45);
  --ok: #059669;
  --ok-soft: rgba(5, 150, 105, 0.10);
  --err: #dc2626;
  --err-soft: rgba(220, 38, 38, 0.08);
  --warn: #d97706;
  --warn-soft: rgba(217, 119, 6, 0.10);
  --shadow: 0 10px 28px rgba(15, 23, 42, 0.10);
}}
* {{ box-sizing: border-box; }}
html, body {{
  height: 100%; margin: 0; overflow-x: clip;
  background: var(--bg); color: var(--text);
  font: 13.5px/1.55 var(--font); -webkit-font-smoothing: antialiased;
}}
button, input, select {{ font: inherit; color: inherit; }}
button:focus-visible, input:focus-visible, select:focus-visible {{
  outline: 2px solid var(--focus-ring); outline-offset: 2px;
}}
button:active {{ transform: translateY(0.5px); }}
button:disabled {{ opacity: 0.5; cursor: not-allowed; }}

.app {{ display: grid; grid-template-rows: auto auto 1fr; height: 100vh; overflow: hidden; }}

/* Topbar */
.topbar {{
  display: flex; align-items: center; gap: 10px; padding: 9px 16px;
  background: var(--surface); border-bottom: 1px solid var(--border);
  z-index: 10; min-width: 0;
}}
.brand {{
  display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 14.5px;
  letter-spacing: -0.02em; white-space: nowrap; cursor: pointer;
}}
.brand-mark {{
  width: 24px; height: 24px; border-radius: 6px; display: grid; place-items: center;
  background: var(--text); color: var(--bg); font-family: var(--mono); font-size: 11.5px; font-weight: 800;
}}
.demo-badge {{
  font-size: 10px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase;
  padding: 2px 7px; border-radius: 999px; background: var(--accent-soft); color: var(--accent);
  border: 1px solid rgba(59,130,246,0.3); white-space: nowrap;
}}
.search-wrap {{ position: relative; flex: 1; min-width: 140px; max-width: 480px; }}
.search-wrap input {{
  width: 100%; background: var(--surface-2); border: 1px solid var(--border);
  border-radius: 8px; padding: 6px 66px 6px 11px; font-size: 13px;
  transition: border-color .15s;
}}
.search-wrap input:focus {{ border-color: var(--accent); outline: none; }}
.search-wrap input.regex-err {{ border-color: var(--err); }}
.regex-btn {{
  position: absolute; right: 30px; top: 50%; transform: translateY(-50%);
  font-family: var(--mono); font-size: 11px; font-weight: 700; color: var(--muted);
  background: transparent; border: 1px solid var(--border); border-radius: 4px;
  padding: 0 5px; cursor: pointer; line-height: 18px;
}}
.regex-btn:hover {{ color: var(--text); border-color: var(--text-2); }}
.regex-btn.active {{ color: #fff; background: var(--accent); border-color: var(--accent); }}
.kbd-hint {{
  position: absolute; right: 8px; top: 50%; transform: translateY(-50%);
  font-family: var(--mono); font-size: 11px; color: var(--muted);
  border: 1px solid var(--border); border-radius: 4px; padding: 0 5px; pointer-events: none;
}}
.top-actions {{ display: flex; align-items: center; gap: 6px; margin-left: auto; flex-wrap: nowrap; }}
.btn {{
  display: inline-flex; align-items: center; gap: 5px;
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text);
  border-radius: 7px; padding: 5px 10px; font-size: 12px; font-weight: 600;
  cursor: pointer; white-space: nowrap; transition: border-color .12s, background .12s;
}}
.btn:hover {{ border-color: var(--border-strong); background: var(--surface-hover); }}
.btn.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
.btn.primary:hover {{ filter: brightness(1.08); }}
.btn.active {{ border-color: var(--accent); color: var(--accent); background: var(--accent-soft); }}
.btn.shield-warn {{ border-color: rgba(245,158,11,0.5); color: var(--warn); background: var(--warn-soft); }}
.btn.shield-ok {{ border-color: rgba(16,185,129,0.45); color: var(--ok); background: var(--ok-soft); }}

/* Demo quick-try strip (only shown in static demo) */
.demo-strip {{
  display: none; align-items: center; gap: 8px; flex-wrap: wrap;
  padding: 7px 16px; background: var(--surface-2); border-bottom: 1px solid var(--border);
  font-size: 12px; color: var(--text-2);
}}
.demo-strip.visible {{ display: flex; }}
.demo-strip strong {{ color: var(--text); font-weight: 650; }}
.try-pill {{
  font-family: var(--mono); font-size: 11.5px; padding: 3px 9px; border-radius: 6px;
  border: 1px solid var(--border-strong); background: var(--surface); color: var(--text);
  cursor: pointer; white-space: nowrap;
}}
.try-pill:hover {{ border-color: var(--accent); color: var(--accent); }}
.try-pill.local-pill {{
  border-color: rgba(16,185,129,0.55); color: var(--ok); background: var(--ok-soft); font-weight: 650;
}}
.try-pill.local-pill:hover {{ background: rgba(16,185,129,0.22); color: var(--ok); }}
.drop-overlay {{
  display: none; position: fixed; inset: 0; z-index: 90;
  background: rgba(15, 23, 42, 0.78); backdrop-filter: blur(4px);
  align-items: center; justify-content: center; padding: 24px;
}}
.drop-overlay.visible {{ display: flex; }}
.drop-box {{
  border: 2px dashed var(--ok); border-radius: 16px; padding: 36px 42px;
  background: var(--surface); text-align: center; max-width: 520px;
  box-shadow: 0 24px 64px rgba(0,0,0,0.45);
}}
.drop-box h2 {{ margin: 0 0 8px; font-size: 19px; color: var(--text); }}
.drop-box p {{ margin: 0; font-size: 13px; color: var(--text-2); line-height: 1.5; }}
.trend-svg {{ width: 100%; height: 112px; display: block; }}
.gh-link {{
  margin-left: auto; font-weight: 650; color: var(--accent); text-decoration: none; white-space: nowrap;
}}
.gh-link:hover {{ text-decoration: underline; }}

/* Workspace Grid */
.workspace {{ display: grid; grid-template-columns: 356px minmax(0, 1fr); min-height: 0; }}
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
  cursor: pointer; display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;
}}
.chip:hover {{ border-color: var(--border-strong); }}
.chip .dot {{ width: 7px; height: 7px; border-radius: 50%; }}
.chip.active {{ border-color: var(--accent); color: var(--text); background: var(--accent-soft); }}
.list-meta {{
  display: flex; justify-content: space-between; align-items: center; gap: 6px; flex-wrap: wrap;
  padding: 6px 10px; font-size: 11px; color: var(--muted); border-bottom: 1px solid var(--border);
}}
.filter-controls {{ display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }}
.filter-ctrl {{
  background: var(--bg-2); color: var(--text-2); border: 1px solid var(--border);
  border-radius: 5px; font-size: 11px; padding: 2px 6px; font-family: var(--mono); cursor: pointer;
}}
.filter-ctrl:hover {{ border-color: var(--border-strong); color: var(--text); }}
.filter-ctrl.err-active {{
  border-color: rgba(239,68,68,0.65); color: var(--err); background: rgba(239,68,68,0.12); font-weight: 700;
}}
.filter-ctrl.pin-active {{
  border-color: rgba(245,158,11,0.7); color: var(--warn); background: rgba(245,158,11,0.14); font-weight: 700;
}}
.pin-star {{ color: var(--warn); font-size: 12px; line-height: 1; }}
.s-tags {{ display: flex; gap: 4px; flex-wrap: wrap; margin-top: 5px; }}
.s-tag-chip {{
  font-family: var(--mono); font-size: 10px; padding: 1px 6px; border-radius: 999px;
  background: var(--accent-soft); color: var(--accent); border: 1px solid rgba(99,102,241,0.28);
  cursor: pointer;
}}
.s-tag-chip:hover, .s-tag-chip.active {{ border-color: var(--accent); background: rgba(99,102,241,0.26); }}
.filter-ctrl.tag-active {{
  border-color: var(--accent); color: var(--accent); background: var(--accent-soft); font-weight: 700;
}}
.btn.pinned-btn {{
  border-color: rgba(245,158,11,0.7); color: var(--warn); background: rgba(245,158,11,0.14); font-weight: 700;
}}
.annot-bar {{
  display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 10px;
  padding: 8px 10px; border-radius: 9px; background: var(--surface); border: 1px solid var(--border);
}}
.annot-tag {{
  display: inline-flex; align-items: center; gap: 4px; font-family: var(--mono); font-size: 11px;
  padding: 2px 7px; border-radius: 999px; background: var(--accent-soft); color: var(--accent);
  border: 1px solid rgba(99,102,241,0.3);
}}
.annot-tag button {{
  border: 0; background: transparent; color: inherit; cursor: pointer; padding: 0 2px;
  font-size: 12px; line-height: 1; opacity: 0.75;
}}
.annot-tag button:hover {{ opacity: 1; }}
.annot-input {{
  background: var(--bg-2); color: var(--text); border: 1px solid var(--border); border-radius: 6px;
  padding: 3px 8px; font-family: var(--mono); font-size: 11.5px; width: 108px;
}}
.note-input {{
  flex: 1; min-width: 180px; background: var(--bg-2); color: var(--text); border: 1px solid var(--border);
  border-radius: 6px; padding: 4px 9px; font-size: 12px;
}}
.note-input:focus, .annot-input:focus {{ outline: none; border-color: var(--accent); }}
.session-list {{ flex: 1; overflow-y: auto; padding: 6px; }}
.s-item {{
  padding: 10px; border-radius: 9px; cursor: pointer; margin-bottom: 3px;
  border: 1px solid transparent; transition: background .1s, border-color .1s;
}}
.s-item:hover {{ background: var(--surface-2); }}
.s-item.active {{ background: var(--surface-2); border-color: var(--accent); }}
.s-row1 {{ display: flex; align-items: center; gap: 6px; margin-bottom: 4px; }}
.agent-tag {{
  font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em;
  padding: 1px 6px; border-radius: 4px; color: #fff; white-space: nowrap;
}}
.s-proj {{ font-family: var(--mono); font-size: 11px; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }}
.s-time {{ font-family: var(--mono); font-size: 10.5px; color: var(--muted); white-space: nowrap; }}
.s-title {{ font-size: 13px; font-weight: 600; color: var(--text); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; line-height: 1.35; }}
.s-stats {{ display: flex; gap: 10px; margin-top: 5px; font-family: var(--mono); font-size: 11px; color: var(--muted); font-variant-numeric: tabular-nums; flex-wrap: wrap; }}
.s-err {{ color: var(--err); font-weight: 700; }}
.hit-snippet {{
  margin-top: 5px; font-size: 11.5px; color: var(--text-2); line-height: 1.4;
  background: var(--bg); border: 1px solid var(--border); border-radius: 6px; padding: 5px 7px;
  overflow-wrap: anywhere;
}}
.hit-snippet mark {{ background: rgba(245, 158, 11, 0.28); color: var(--text); padding: 0 2px; border-radius: 3px; }}

/* Main Pane */
.main {{ overflow-y: auto; padding: 20px 26px 56px; min-height: 0; min-width: 0; }}
.detail-head {{ border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 16px; }}
.detail-top {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }}
.detail-id-row {{ display: flex; align-items: center; gap: 8px; min-width: 0; flex-wrap: wrap; }}
.detail-actions {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
.export-wrap {{ position: relative; display: inline-flex; }}
.export-menu {{
  display: none; position: absolute; right: 0; top: calc(100% + 5px); z-index: 35;
  min-width: 215px; background: var(--surface); border: 1px solid var(--border);
  border-radius: 9px; padding: 5px; box-shadow: var(--shadow);
}}
.export-menu.open {{ display: flex; flex-direction: column; gap: 2px; }}
.export-opt {{
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  width: 100%; text-align: left; background: transparent; border: 0; color: var(--text);
  font-size: 12px; padding: 7px 9px; border-radius: 6px; cursor: pointer;
}}
.export-opt:hover {{ background: var(--surface-2); }}
.export-opt span {{ font-family: var(--mono); font-size: 10.5px; color: var(--muted); }}
.detail-title {{
  margin: 8px 0 4px; font-size: 20px; font-weight: 700; font-style: normal;
  letter-spacing: -0.02em; line-height: 1.28; overflow-wrap: anywhere; min-width: 0;
}}
.detail-sub {{ font-family: var(--mono); font-size: 11.5px; color: var(--muted); display: flex; gap: 6px 14px; flex-wrap: wrap; }}
.kpi-grid {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(122px, 1fr));
  gap: 8px; margin: 10px 0;
}}
.kpi {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 9px; padding: 9px 11px;
}}
.kpi .k {{ font-size: 10.5px; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }}
.kpi .v {{ font-size: 17px; font-weight: 700; font-family: var(--mono); font-variant-numeric: tabular-nums; margin-top: 2px; }}

/* Waterfall & Radar Cards */
.chart-card {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
  padding: 10px 14px; margin-bottom: 14px;
}}
.chart-head {{ display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-size: 11px; color: var(--muted); margin-bottom: 6px; }}
.chart-svg {{ width: 100%; height: 68px; display: block; }}
.wf-bar {{ cursor: pointer; transition: opacity .12s; }}
.wf-bar:hover rect {{ opacity: 1 !important; filter: brightness(1.18); }}

/* Filter bar inside detail */
.detail-bar {{ display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }}
.tab-btn {{
  padding: 4px 10px; border-radius: 6px; border: 1px solid var(--border);
  background: var(--surface); color: var(--text-2); font-size: 12px; font-weight: 600;
  cursor: pointer; white-space: nowrap;
}}
.tab-btn:hover {{ border-color: var(--border-strong); }}
.tab-btn.active {{ border-color: var(--accent); color: var(--accent); background: var(--accent-soft); }}

/* Interactive File Blame pills */
.files-strip {{ display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }}
.files-label {{ font-size: 11px; color: var(--muted); margin-right: 2px; }}
.file-pill {{
  font-family: var(--mono); font-size: 11px; padding: 3px 8px; border-radius: 5px;
  background: var(--surface); border: 1px solid var(--border); color: var(--text-2);
  cursor: pointer; white-space: nowrap; transition: border-color .12s, background .12s;
}}
.file-pill:hover {{ border-color: var(--accent); color: var(--text); background: var(--accent-soft); }}
.file-pill.edited {{ border-color: rgba(16,185,129,0.45); color: var(--ok); }}

/* Turns */
.turn {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
  padding: 13px 15px; margin-bottom: 10px;
}}
.turn.user {{ border-left: 3px solid var(--accent); }}
.turn.assistant {{ border-left: 3px solid var(--ok); }}
.turn.highlighted {{ box-shadow: 0 0 0 2px var(--warn); }}
.turn-head {{ display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; align-items: center; font-size: 11.5px; color: var(--muted); margin-bottom: 7px; font-family: var(--mono); }}
.turn-meta {{ display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
.turn-copy {{
  background: transparent; color: var(--muted); border: 1px solid var(--border);
  border-radius: 5px; font-size: 10.5px; padding: 1px 7px; font-family: var(--mono);
  cursor: pointer; transition: border-color .12s, color .12s;
}}
.turn-copy:hover {{ border-color: var(--accent); color: var(--text); }}
.turn-role {{ font-weight: 700; text-transform: uppercase; color: var(--text); letter-spacing: .04em; }}
.turn-body {{ margin: 0; white-space: pre-wrap; word-break: break-word; font-family: inherit; color: var(--text); }}
.turn-md {{ margin: 0; font-size: 13.5px; line-height: 1.62; color: var(--text); word-break: break-word; }}
.turn-md p {{ margin: 0 0 8px; white-space: pre-wrap; }}
.turn-md p:last-child {{ margin-bottom: 0; }}
.turn-md h3, .turn-md h4 {{ margin: 10px 0 6px; font-size: 14px; font-weight: 700; color: var(--text); }}
.turn-md code {{
  font-family: var(--mono); font-size: 12px; padding: 1px 5px; border-radius: 4px;
  background: var(--bg); border: 1px solid var(--border); color: var(--text);
}}
.code-block {{
  margin: 8px 0; border-radius: 8px; border: 1px solid var(--border);
  background: var(--bg); overflow: hidden;
}}
.code-head {{
  display: flex; justify-content: space-between; align-items: center;
  padding: 4px 10px; background: var(--surface-2); border-bottom: 1px solid var(--border);
  font-family: var(--mono); font-size: 11px; color: var(--muted);
}}
.code-copy {{
  background: transparent; color: var(--muted); border: 1px solid var(--border);
  border-radius: 4px; padding: 1px 7px; font-size: 10.5px; font-family: var(--mono); cursor: pointer;
}}
.code-copy:hover {{ border-color: var(--accent); color: var(--text); }}
.code-block pre {{
  margin: 0; padding: 10px 12px; overflow-x: auto; font-family: var(--mono);
  font-size: 12px; line-height: 1.5; color: var(--text);
}}
.code-block pre code {{ background: none; border: 0; padding: 0; font-size: inherit; }}
.install-item {{
  margin-bottom: 12px; padding: 10px 12px; border-radius: 8px;
  border: 1px solid var(--border); background: var(--bg);
}}
.install-item-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px; font-size: 12px; font-weight: 650; color: var(--text); }}
.install-item code {{ display: block; font-family: var(--mono); font-size: 12px; color: var(--ok); overflow-x: auto; white-space: pre; }}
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
.tc.err {{ border-color: rgba(239,68,68,0.55); background: var(--err-soft); }}
.tc-top {{ display: flex; align-items: center; gap: 8px; min-width: 0; }}
.tc-kind {{
  font-size: 9.5px; font-weight: 700; text-transform: uppercase; padding: 1px 5px;
  border-radius: 4px; background: var(--surface-2); color: var(--muted); border: 1px solid var(--border); white-space: nowrap;
}}
.tc-name {{ font-weight: 700; color: var(--accent); white-space: nowrap; }}
.tc-arg {{ color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; min-width: 0; }}
.tc-out {{
  margin-top: 6px; padding-top: 6px; border-top: 1px dashed var(--border);
  color: var(--text-2); white-space: pre-wrap; word-break: break-word; max-height: 150px; overflow: auto;
}}

/* Analytics Dashboard */
.analytics-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr)); gap: 14px; margin-top: 14px; }}
.card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; min-width: 0; }}
.card h3 {{ margin: 0 0 10px; font-size: 12.5px; font-style: normal; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }}
.model-row {{
  display: grid; grid-template-columns: minmax(110px, 190px) minmax(0, 1fr) auto;
  align-items: center; gap: 10px; margin-bottom: 8px; font-size: 12px;
}}
.model-row.clickable {{ cursor: pointer; padding: 3px 4px; border-radius: 6px; }}
.model-row.clickable:hover {{ background: var(--surface-2); }}
.proj-row {{
  display: grid; grid-template-columns: minmax(140px, 200px) minmax(60px, 1fr) minmax(370px, 410px);
  align-items: center; gap: 12px; padding: 6px 6px; border-radius: 7px; font-size: 12px;
  cursor: pointer; border-bottom: 1px solid color-mix(in srgb, var(--border) 55%, transparent);
}}
.proj-row:last-child {{ border-bottom: none; }}
.proj-row:hover {{ background: var(--surface-2); }}
.proj-meta {{ display: flex; align-items: center; gap: 7px; flex-wrap: nowrap; justify-content: flex-end; font-family: var(--mono); font-size: 11px; color: var(--text-2); font-variant-numeric: tabular-nums; white-space: nowrap; }}
@media (max-width: 960px) {{
  .model-row {{ grid-template-columns: minmax(90px, 130px) minmax(0, 1fr) auto; gap: 6px; }}
  .proj-row {{ grid-template-columns: 1fr; gap: 5px; }}
  .proj-meta {{ justify-content: flex-start; flex-wrap: wrap; }}
}}
.bar-row {{
  display: grid; grid-template-columns: 112px minmax(0, 1fr) 82px;
  align-items: center; gap: 8px; margin-bottom: 8px; font-size: 12px;
}}
.bar-row.clickable {{ cursor: pointer; padding: 3px 4px; border-radius: 6px; }}
.bar-row.clickable:hover {{ background: var(--surface-2); }}
.bar-track {{ height: 8px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }}
.bar-fill {{ height: 100%; border-radius: 999px; }}
.bar-val {{ font-family: var(--mono); text-align: right; color: var(--text-2); font-size: 11.5px; font-variant-numeric: tabular-nums; white-space: nowrap; }}

/* Shield Banner */
.shield-banner {{
  display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
  padding: 12px 15px; border-radius: 10px; margin-top: 14px;
  border: 1px solid rgba(245,158,11,0.45); background: var(--warn-soft);
}}
.shield-banner.ok {{ border-color: rgba(16,185,129,0.45); background: var(--ok-soft); }}

/* Blame cards */
.blame-card {{
  background: var(--surface-2); border: 1px solid var(--border); border-radius: 9px;
  padding: 11px 13px; margin-bottom: 10px;
}}
.blame-card-head {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 6px; }}
.blame-why {{ font-size: 12.5px; color: var(--text); margin: 4px 0; }}
.blame-out {{ font-size: 12px; color: var(--text-2); margin: 4px 0 0; font-family: var(--mono); }}

/* Modal */
.modal-backdrop {{
  position: fixed; inset: 0; background: rgba(0,0,0,0.64); display: none;
  place-items: center; z-index: 50; padding: 18px;
}}
.modal-backdrop.open {{ display: grid; }}
.modal {{
  width: min(840px, 100%); max-height: 86vh; display: flex; flex-direction: column;
  background: var(--surface); border: 1px solid var(--border-strong); border-radius: 12px;
  box-shadow: var(--shadow); overflow: hidden;
}}
.modal-head {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 12px 16px; border-bottom: 1px solid var(--border); }}
.modal-controls {{ display: flex; gap: 10px; align-items: center; padding: 10px 16px; border-bottom: 1px solid var(--border); background: var(--surface-2); flex-wrap: wrap; }}
.modal-body {{ padding: 14px 16px; overflow: auto; flex: 1; }}
.modal-body pre {{ margin: 0; white-space: pre-wrap; word-break: break-word; font-family: var(--mono); font-size: 12px; line-height: 1.55; }}
.cmd-modal {{ width: min(600px, 100%); max-height: 74vh; }}
.cmd-input {{
  width: 100%; border: 0; border-bottom: 1px solid var(--border); background: var(--bg-2);
  color: var(--text); padding: 13px 16px; font-size: 14px; font-family: var(--sans);
}}
.cmd-input:focus {{ outline: none; }}
.cmd-list {{ overflow-y: auto; max-height: 400px; padding: 6px; }}
.cmd-row {{
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 9px 11px; border-radius: 8px; cursor: pointer; font-size: 13px; color: var(--text);
}}
.cmd-row:hover, .cmd-row.active {{ background: var(--accent-soft); color: var(--text); }}
.cmd-row-left {{ display: flex; align-items: center; gap: 8px; min-width: 0; flex: 1; }}
.cmd-cat {{
  font-family: var(--mono); font-size: 10px; text-transform: uppercase; letter-spacing: .04em;
  padding: 1px 6px; border-radius: 4px; background: var(--surface-2); color: var(--muted); flex-shrink: 0;
}}
.cmd-label {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.cmd-kbd {{
  font-family: var(--mono); font-size: 11px; color: var(--muted); padding: 1px 6px;
  border: 1px solid var(--border); border-radius: 4px; flex-shrink: 0;
}}

.empty {{ text-align: center; padding: 56px 20px; color: var(--muted); }}
@media (max-width: 860px) {{
  .topbar {{ flex-wrap: wrap; }}
  .search-wrap {{ order: 3; max-width: 100%; flex-basis: 100%; }}
  .workspace {{ grid-template-columns: 1fr; }}
  .sidebar {{ max-height: 38vh; border-right: 0; border-bottom: 1px solid var(--border); }}
  .main {{ padding: 14px 14px 48px; }}
  .top-actions .hide-sm {{ display: none; }}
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
      <input id="global-search" type="search" placeholder="Search across 16 agents, files, errors, or CJK keywords…" autocomplete="off" />
      <button type="button" class="regex-btn" id="btn-regex-search" title="Toggle Regular Expression search (.*)">.*</button>
      <span class="kbd-hint">/</span>
    </div>
    <div class="top-actions">
      <button class="btn primary" id="btn-install-local" style="display:none" title="Run session-loom on your own 16 local agents in 1 command">Run Locally</button>
      <button class="btn" id="btn-cmd-palette" title="Open Command Palette (Cmd+K / Ctrl+K)">⌘K</button>
      <button class="btn" id="btn-prompts" title="Browse & copy your best reusable prompts across all 16 agents">Prompts</button>
      <button class="btn" id="btn-commands" title="Explore & copy deduplicated shell commands executed across all 16 agents">Commands</button>
      <button class="btn" id="btn-compare" title="Compare two sessions side by side (c)">Compare</button>
      <button class="btn" id="btn-distill" title="Distill AGENTS.md from multi-agent history (d)">Distill</button>
      <button class="btn" id="btn-stats">Analytics</button>
      <button class="btn hide-sm" id="btn-live" title="Toggle live 5s auto-sync">Live</button>
      <button class="btn hide-sm" id="btn-sync">Sync</button>
      <button class="btn" id="btn-theme" title="Toggle theme (t)">Theme</button>
    </div>
  </header>

  <div class="demo-strip" id="demo-strip">
    <strong>Try in 1 click:</strong>
    <button class="try-pill local-pill" id="btn-open-local" title="Parse your own Claude Code / Codex / Gemini / Antigravity / Cline / Continue .jsonl or .json in this browser — 0 bytes uploaded">Drop / Open Your Own .jsonl (100% Local)</button>
    <input type="file" id="local-file-input" accept=".jsonl,.json,.txt" multiple hidden />
    <span id="local-status" style="display:none;font-size:11.5px;color:var(--ok);font-weight:600"></span>
    <button class="try-pill" id="try-blame">Why did redis_lock.py change?</button>
    <button class="try-pill" id="try-distill">Distill payment-api → AGENTS.md</button>
    <button class="try-pill" id="try-cjk">Search CJK "两阶段"</button>
    <button class="try-pill" id="try-handoff">Preview Auto-Redacted Handoff</button>
    <a class="gh-link" href="https://github.com/lostxiaoq/session-loom" target="_blank" rel="noopener">★ Star on GitHub →</a>
  </div>
  <div class="drop-overlay" id="drop-overlay">
    <div class="drop-box">
      <h2>Drop Your Own AI Session File</h2>
      <p>Supports Claude Code, Codex CLI, Antigravity, Gemini CLI, Cline/Roo/Kilo, Continue.dev &amp; Copilot (<code>.jsonl</code> / <code>.json</code>).<br/><strong>100% client-side in your browser — 0 bytes uploaded, secrets auto-redacted.</strong></p>
    </div>
  </div>

  <div class="workspace">
    <aside class="sidebar">
      <div class="agent-chips" id="agent-chips"></div>
      <div class="list-meta">
        <span id="list-count">Loading…</span>
        <div class="filter-controls">
          <button type="button" id="btn-pinned-only" class="filter-ctrl" title="Show only pinned/bookmarked sessions (b)">★ Pinned</button>
          <button type="button" id="btn-tag-filter" class="filter-ctrl tag-active" style="display:none" title="Click to clear active tag filter"></button>
          <button type="button" id="btn-errors-only" class="filter-ctrl" title="Show only sessions with tool errors (f)">Errors</button>
          <select id="project-select" class="filter-ctrl" title="Filter by project" style="max-width:118px">
            <option value="">All projects</option>
          </select>
          <select id="since-select" class="filter-ctrl" title="Filter by time window">
            <option value="">All time</option>
            <option value="24h">24h</option>
            <option value="7d">7d</option>
            <option value="30d">30d</option>
          </select>
          <select id="sort-select" class="filter-ctrl" title="Sort sessions">
            <option value="recent">Recent</option>
            <option value="cost">Highest Cost</option>
            <option value="tokens">Most Tokens</option>
            <option value="errors">Most Errors</option>
          </select>
        </div>
      </div>
      <div class="session-list" id="session-list"></div>
    </aside>
    <main class="main" id="main-pane">
      <div class="empty">Select a session to inspect its timeline, token waterfall, file blame, or generate a cross-agent handoff.</div>
    </main>
  </div>
</div>

<!-- Handoff Modal -->
<div class="modal-backdrop" id="handoff-modal">
  <div class="modal">
    <div class="modal-head">
      <strong>Cross-Agent Handoff Brief (Auto-Redacted)</strong>
      <div style="display:flex;gap:8px">
        <button class="btn primary" id="btn-copy-handoff">Copy Brief</button>
        <button class="btn" data-close="handoff-modal">Close</button>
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

<!-- Distill AGENTS.md Modal -->
<div class="modal-backdrop" id="distill-modal">
  <div class="modal">
    <div class="modal-head">
      <strong>Distill Project Memory → AGENTS.md</strong>
      <div style="display:flex;gap:8px">
        <button class="btn primary" id="btn-copy-distill">Copy AGENTS.md</button>
        <button class="btn" data-close="distill-modal">Close</button>
      </div>
    </div>
    <div class="modal-controls">
      <label style="font-size:12px;color:var(--muted)">Project:
        <select id="distill-proj" class="btn" style="padding:3px 8px"></select>
      </label>
      <span style="font-size:12px;color:var(--muted)">Deterministic extraction across all coding agents — zero LLM API cost.</span>
    </div>
    <div class="modal-body"><pre id="distill-text"></pre></div>
  </div>
</div>

<!-- File Blame ("Why did this file change?") Modal -->
<div class="modal-backdrop" id="blame-modal">
  <div class="modal">
    <div class="modal-head">
      <strong id="blame-title">File History Across Agents</strong>
      <button class="btn" data-close="blame-modal">Close</button>
    </div>
    <div class="modal-body" id="blame-body"></div>
  </div>
</div>

<!-- Compare Two Sessions Modal -->
<div class="modal-backdrop" id="compare-modal">
  <div class="modal">
    <div class="modal-head">
      <strong>Cross-Agent Session Diff</strong>
      <button class="btn" data-close="compare-modal">Close</button>
    </div>
    <div class="modal-controls">
      <label style="font-size:12px;color:var(--muted)">Left:
        <select id="cmp-left" class="btn" style="padding:3px 8px;max-width:280px"></select>
      </label>
      <label style="font-size:12px;color:var(--muted)">Right:
        <select id="cmp-right" class="btn" style="padding:3px 8px;max-width:280px"></select>
      </label>
    </div>
    <div class="modal-body" id="compare-body"></div>
  </div>
</div>

<!-- Keyboard Shortcuts Modal -->
<div class="modal-backdrop" id="help-modal">
  <div class="modal" style="max-width:520px">
    <div class="modal-head">
      <strong>Keyboard Shortcuts</strong>
      <button class="btn" data-close="help-modal">Close</button>
    </div>
    <div class="modal-body">
      <table style="width:100%;border-collapse:collapse;font-family:var(--mono);font-size:12.5px">
        <tbody>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px;width:90px"><strong>⌘K / ^K</strong></td><td style="padding:7px 6px;color:var(--text-2)">Open Command Palette (actions, sessions, tags)</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>/</strong></td><td style="padding:7px 6px;color:var(--text-2)">Focus global cross-agent search</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>j / k</strong></td><td style="padding:7px 6px;color:var(--text-2)">Next / previous session</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>h</strong></td><td style="padding:7px 6px;color:var(--text-2)">Open Cross-Agent Handoff Brief</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>p</strong></td><td style="padding:7px 6px;color:var(--text-2)">Generate GitHub PR "Why" Notes</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>r</strong></td><td style="padding:7px 6px;color:var(--text-2)">Copy native Resume / Teleport command</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>c</strong></td><td style="padding:7px 6px;color:var(--text-2)">Open Cross-Agent Session Diff / Compare</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>d</strong></td><td style="padding:7px 6px;color:var(--text-2)">Open AGENTS.md Project Memory Distiller</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>e</strong></td><td style="padding:7px 6px;color:var(--text-2)">Export redacted standalone HTML replay</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>s</strong></td><td style="padding:7px 6px;color:var(--text-2)">Pin / unpin current session</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>b</strong></td><td style="padding:7px 6px;color:var(--text-2)">Toggle ★ Pinned session filter</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>f</strong></td><td style="padding:7px 6px;color:var(--text-2)">Toggle Errors-only session filter</td></tr>
          <tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 6px"><strong>t</strong></td><td style="padding:7px 6px;color:var(--text-2)">Toggle Dark Carbon / Warm Paper theme</td></tr>
          <tr><td style="padding:7px 6px"><strong>? / Esc</strong></td><td style="padding:7px 6px;color:var(--text-2)">Show this help / close active modal</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</div>

<!-- PR Notes ("Why These Changes Were Made") Modal -->
<div class="modal-backdrop" id="pr-notes-modal">
  <div class="modal">
    <div class="modal-head">
      <strong>GitHub PR "AI Context &amp; Why" Notes (Auto-Redacted)</strong>
      <div style="display:flex;gap:8px">
        <button class="btn primary" id="btn-copy-pr-notes">Copy for GitHub PR</button>
        <button class="btn" data-close="pr-notes-modal">Close</button>
      </div>
    </div>
    <div class="modal-controls">
      <label style="font-size:12px;color:var(--muted);display:inline-flex;align-items:center;gap:6px;cursor:pointer">
        <input type="checkbox" id="pr-notes-collapsible" /> Wrap in collapsible <code>&lt;details&gt;</code> block
      </label>
      <span style="font-size:12px;color:var(--muted)">Ready to paste into your PR description — zero LLM API cost.</span>
    </div>
    <div class="modal-body"><pre id="pr-notes-text"></pre></div>
  </div>
</div>

<!-- Run Locally Modal (Demo Mode) -->
<div class="modal-backdrop" id="install-modal">
  <div class="modal" style="max-width:640px">
    <div class="modal-head">
      <strong>Run session-loom Locally (Zero Dependencies)</strong>
      <button class="btn" data-close="install-modal">Close</button>
    </div>
    <div class="modal-body">
      <p style="margin:0 0 12px;font-size:13px;color:var(--text-2)">Python 3.10+ stdlib + SQLite FTS5 only. Auto-discovers all <strong>16 local AI coding agents</strong> (Claude Code, Codex, Cursor, Copilot, Antigravity, Gemini CLI, Cline, Roo Code, Kilo Code, Continue, OpenCode, Goose, Crush, Aider, Pi, Hermes).</p>
      <div class="install-item">
        <div class="install-item-head"><span>1. 1-Command Full Setup (Sync + 30-Day Purge Shield + Vault + 17-Tool MCP)</span><button type="button" class="btn copy-cmd-btn" data-cmd="uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom init --apply">Copy</button></div>
        <code>uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom init --apply</code>
      </div>
      <div class="install-item">
        <div class="install-item-head"><span>2. Launch Local Web UI Instantly (via uvx)</span><button type="button" class="btn copy-cmd-btn" data-cmd="uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom ui">Copy</button></div>
        <code>uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom ui</code>
      </div>
      <div class="install-item">
        <div class="install-item-head"><span>3. Or Install Globally with 1-Line Script</span><button type="button" class="btn copy-cmd-btn" data-cmd="curl -fsSL https://raw.githubusercontent.com/lostxiaoq/session-loom/main/install.sh | sh">Copy</button></div>
        <code>curl -fsSL https://raw.githubusercontent.com/lostxiaoq/session-loom/main/install.sh | sh</code>
      </div>
      <div class="install-item">
        <div class="install-item-head"><span>4. Terminal Spend, Model Breakdown &amp; Friction Dashboard</span><button type="button" class="btn copy-cmd-btn" data-cmd="session-loom top --since 7d">Copy</button></div>
        <code>session-loom top --since 7d</code>
      </div>
      <div class="install-item">
        <div class="install-item-head"><span>5. Audit Local Transcripts for Leaked API Keys &amp; Tool/MCP Failures</span><button type="button" class="btn copy-cmd-btn" data-cmd="session-loom audit &amp;&amp; session-loom tools --failed">Copy</button></div>
        <code>session-loom audit &amp;&amp; session-loom tools --failed</code>
      </div>
    </div>
  </div>
</div>

<!-- Command Palette (Cmd+K / Ctrl+K) -->
<div class="modal-backdrop" id="cmd-palette">
  <div class="modal cmd-modal">
    <input id="cmd-input" class="cmd-input" type="search" placeholder="Type a command, session title, project, or #tag…" autocomplete="off" />
    <div id="cmd-list" class="cmd-list"></div>
  </div>
</div>

<!-- Cross-Agent Prompt Library Modal -->
<div class="modal-backdrop" id="prompts-modal">
  <div class="modal">
    <div class="modal-head">
      <strong>Cross-Agent Prompt Library (Auto-Redacted)</strong>
      <button class="btn" data-close="prompts-modal">Close</button>
    </div>
    <div class="modal-controls">
      <div id="prompts-cats" style="display:flex;gap:5px;flex-wrap:wrap">
        <button type="button" class="chip active" data-pcat="">All</button>
        <button type="button" class="chip" data-pcat="bugfix">bugfix</button>
        <button type="button" class="chip" data-pcat="testing">testing</button>
        <button type="button" class="chip" data-pcat="performance">performance</button>
        <button type="button" class="chip" data-pcat="architecture">architecture</button>
        <button type="button" class="chip" data-pcat="security">security</button>
      </div>
      <input id="prompts-search" class="filter-ctrl" type="search" placeholder="Filter prompts…" style="margin-left:auto;min-width:170px;padding:4px 8px;font-size:12px" />
    </div>
    <div class="modal-body" id="prompts-body"></div>
  </div>
</div>

<!-- Cross-Agent Shell Command History Modal -->
<div class="modal-backdrop" id="commands-modal">
  <div class="modal">
    <div class="modal-head">
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
        <strong>Cross-Agent Shell Command History (Auto-Redacted)</strong>
        <span class="tc-kind" id="commands-summary"></span>
      </div>
      <button class="btn" data-close="commands-modal">Close</button>
    </div>
    <div class="modal-controls">
      <div id="commands-status" style="display:flex;gap:5px;flex-wrap:wrap">
        <button type="button" class="chip active" data-cstat="">All</button>
        <button type="button" class="chip" data-cstat="succeeded">Succeeded</button>
        <button type="button" class="chip" data-cstat="failed">Failed</button>
      </div>
      <input id="commands-search" class="filter-ctrl" type="search" placeholder="Filter shell commands, projects, or agents…" style="margin-left:auto;min-width:200px;padding:4px 8px;font-size:12px" />
    </div>
    <div class="modal-body" id="commands-body"></div>
  </div>
</div>

{embedded}
<script>
const AGENT_COLORS = {{
  claude: '#d97757',
  codex: '#10a37f',
  cursor: '#22c55e',
  copilot: '#0ea5e9',
  antigravity: '#3b82f6',
  gemini: '#f59e0b',
  cline: '#14b8a6',
  roo: '#f43f5e',
  kilo: '#eab308',
  continue: '#8b5cf6',
  opencode: '#06b6d4',
  goose: '#38bdf8',
  crush: '#f472b6',
  aider: '#eab308',
  pi: '#e11d48',
  hermes: '#6366f1',
}};

const demoEl = document.getElementById('loom-demo-bundle');
const DEMO = demoEl ? JSON.parse(demoEl.textContent) : null;
if (DEMO) {{
  document.getElementById('mode-badge').style.display = 'inline-block';
  document.getElementById('btn-install-local').style.display = 'inline-flex';
  document.getElementById('demo-strip').classList.add('visible');
  document.getElementById('btn-sync').style.display = 'none';
  document.getElementById('btn-live').style.display = 'none';
}}

const state = {{
  sessions: [],
  hits: null,
  stats: null,
  guard: null,
  agentFilter: '',
  projectFilter: '',
  sinceFilter: '',
  analyticsSince: '',
  analyticsProjectSort: 'cost',
  errorsOnly: false,
  pinnedOnly: false,
  tagFilter: '',
  sortBy: 'recent',
  query: '',
  turnQuery: '',
  selectedId: null,
  selectedSession: null,
  highlightTurn: null,
  turnFilter: 'all',
  view: 'session',
}};

const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));
const fmtTok = n => n >= 1e9 ? (n/1e9).toFixed(2)+'B' : n >= 1e6 ? (n/1e6).toFixed(2)+'M' : n >= 1e3 ? (n/1e3).toFixed(1)+'K' : String(n||0);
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

const DEMO_ANNOT_KEY = 'session-loom-demo-annots-v1';
function hydrateDemoAnnotations() {{
  if (!DEMO || !Array.isArray(DEMO.sessions)) return;
  try {{
    const saved = JSON.parse(localStorage.getItem(DEMO_ANNOT_KEY) || '{{}}');
    for (const s of DEMO.sessions) {{
      const ov = saved[s.id];
      if (ov && typeof ov === 'object') {{
        if (typeof ov.pinned === 'boolean') s.pinned = ov.pinned;
        if (Array.isArray(ov.tags)) s.tags = ov.tags;
        if (typeof ov.note === 'string') s.note = ov.note;
      }}
    }}
  }} catch (_) {{}}
}}

function persistDemoAnnotations() {{
  if (!DEMO || !Array.isArray(DEMO.sessions)) return;
  try {{
    const out = {{}};
    for (const s of DEMO.sessions) {{
      if (s.pinned || (s.tags && s.tags.length) || s.note) {{
        out[s.id] = {{ pinned: Boolean(s.pinned), tags: s.tags || [], note: s.note || '' }};
      }}
    }}
    localStorage.setItem(DEMO_ANNOT_KEY, JSON.stringify(out));
  }} catch (_) {{}}
}}

function normalizeClientTag(raw) {{
  return String(raw || '').trim().replace(/^#+/, '').toLowerCase().replace(/[^\\w.\\-\\u4e00-\\u9fff]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 32);
}}

async function saveSessionAnnotation(sid, patch) {{
  if (DEMO) {{
    const target = DEMO.sessions.find(x => x.id === sid);
    if (!target) return null;
    if (typeof patch.pinned === 'boolean') target.pinned = patch.pinned;
    let tags = Array.isArray(target.tags) ? target.tags.slice() : [];
    if (Array.isArray(patch.add_tags)) {{
      for (const raw of patch.add_tags) {{
        const t = normalizeClientTag(raw);
        if (t && !tags.includes(t) && tags.length < 20) tags.push(t);
      }}
    }}
    if (Array.isArray(patch.remove_tags)) {{
      const rm = new Set(patch.remove_tags.map(normalizeClientTag));
      tags = tags.filter(t => !rm.has(t));
    }}
    target.tags = tags;
    if (typeof patch.note === 'string') target.note = patch.note.trim().slice(0, 1000);
    persistDemoAnnotations();
    return {{ session_id: sid, pinned: Boolean(target.pinned), tags: target.tags, note: target.note || '' }};
  }}
  const res = await fetch(`/api/sessions/${{encodeURIComponent(sid)}}/annotate`, {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify(patch),
  }});
  if (!res.ok) throw new Error('HTTP ' + res.status);
  return res.json();
}}

function demoApi(path) {{
  const u = new URL(path, 'http://local');
  if (u.pathname === '/api/stats') {{
    const since = u.searchParams.get('since') || '';
    if (!since && !DEMO._dirty) return DEMO.stats;
    const cutoff = demoSinceCutoff(since);
    const rows = DEMO.sessions.filter(s => !cutoff || String(s.updated_at || '') >= cutoff);
    const byAg = {{}}, byPr = {{}}, byMdl = {{}}, byDay = {{}}, files = {{}};
    let turns = 0, tools = 0, cost = 0, saved = 0, inT = 0, outT = 0, crT = 0, cwT = 0, rT = 0;
    for (const s of rows) {{
      const us = s.usage || {{}};
      turns += s.turn_count || 0;
      tools += s.tool_call_count || 0;
      cost += s.estimated_cost_usd || 0;
      const sSaved = s.cache_savings_usd || 0;
      saved += sSaved;
      inT += us.input_tokens || 0;
      outT += us.output_tokens || 0;
      crT += us.cache_read_tokens || 0;
      cwT += us.cache_write_tokens || 0;
      rT += us.reasoning_tokens || 0;
      const ag = byAg[s.agent] || (byAg[s.agent] = {{ agent: s.agent, sessions: 0, total_tokens: 0, estimated_cost_usd: 0, cache_savings_usd: 0 }});
      ag.sessions += 1; ag.total_tokens += us.total_tokens || 0; ag.estimated_cost_usd += s.estimated_cost_usd || 0; ag.cache_savings_usd += sSaved;
      const pr = byPr[s.project] || (byPr[s.project] = {{ project: s.project, sessions: 0, agents: [], total_tokens: 0, estimated_cost_usd: 0 }});
      pr.sessions += 1; if (!pr.agents.includes(s.agent)) pr.agents.push(s.agent); pr.total_tokens += us.total_tokens || 0; pr.estimated_cost_usd += s.estimated_cost_usd || 0;
      const mName = s.model || '(unknown)';
      const ms = byMdl[mName] || (byMdl[mName] = {{ model: mName, sessions: 0, total_tokens: 0, cache_read_tokens: 0, estimated_cost_usd: 0, cache_savings_usd: 0 }});
      ms.sessions += 1; ms.total_tokens += us.total_tokens || 0; ms.cache_read_tokens += us.cache_read_tokens || 0; ms.estimated_cost_usd += s.estimated_cost_usd || 0; ms.cache_savings_usd += sSaved;
      const day = String(s.updated_at || '').slice(0, 10);
      if (day.length === 10 && day[4] === '-') {{
        const ds = byDay[day] || (byDay[day] = {{ day, sessions: 0, total_tokens: 0, estimated_cost_usd: 0, cache_savings_usd: 0 }});
        ds.sessions += 1; ds.total_tokens += us.total_tokens || 0; ds.estimated_cost_usd += s.estimated_cost_usd || 0; ds.cache_savings_usd += sSaved;
      }}
      for (const f of (s.files_edited || [])) files[f] = (files[f] || 0) + 1;
    }}
    const tot = inT + outT + crT + cwT + rT;
    const denom = inT + crT + cwT;
    return {{
      total_sessions: rows.length,
      total_turns: turns,
      total_tool_calls: tools,
      usage: {{ total_tokens: tot, cache_hit_ratio: denom ? crT / denom : 0 }},
      estimated_cost_usd: cost,
      cache_savings_usd: saved,
      by_agent: Object.values(byAg).sort((a, b) => b.sessions - a.sessions),
      by_project: Object.values(byPr).sort((a, b) => b.sessions - a.sessions),
      by_model: Object.values(byMdl).sort((a, b) => (b.estimated_cost_usd - a.estimated_cost_usd) || (b.sessions - a.sessions)).slice(0, 12),
      by_day: Object.values(byDay).sort((a, b) => a.day.localeCompare(b.day)).slice(-30),
      heatmap_days: Object.values(byDay).sort((a, b) => a.day.localeCompare(b.day)).slice(-140),
      active_days: Object.keys(byDay).length,
      longest_streak_days: (() => {{
        const ds = Object.keys(byDay).sort();
        let best = 0, cur = 0, prev = null;
        for (const d of ds) {{
          const ms = Date.parse(d + 'T00:00:00Z');
          if (!Number.isFinite(ms)) continue;
          cur = (prev !== null && Math.round((ms - prev) / 86400000) === 1) ? cur + 1 : 1;
          if (cur > best) best = cur;
          prev = ms;
        }}
        return best;
      }})(),
      top_edited_files: Object.entries(files).map(([file, sessions]) => ({{ file, sessions }})).sort((a, b) => b.sessions - a.sessions),
    }};
  }}
  if (u.pathname === '/api/waste') {{
    const since = u.searchParams.get('since') || '';
    const cutoff = demoSinceCutoff(since);
    const items = DEMO.waste || [];
    if (!cutoff) return items;
    const allowed = new Set(DEMO.sessions.filter(s => String(s.updated_at || '') >= cutoff).map(s => s.id));
    return items.filter(w => allowed.has(w.id));
  }}
  if (u.pathname === '/api/guard') return DEMO.guard;
  if (u.pathname === '/api/audit') return DEMO.audit || {{ sessions_scanned: DEMO.sessions.length, sessions_with_secrets: 0, total_findings: 0, by_kind: [], by_agent: [], findings: [] }};
  if (u.pathname === '/api/prompts') {{
    const cat = (u.searchParams.get('category') || '').toLowerCase();
    let list = DEMO.prompts || [];
    if (DEMO._dirty) {{
      list = DEMO.sessions.flatMap(s => (s.turns || []).filter(t => t.role === 'user' && (t.text || '').trim().length >= 28).map(t => ({{
        session_id: s.id, agent: s.agent, project: s.project, title: s.title, turn_index: t.index,
        updated_at: s.updated_at, category: 'general', pinned: Boolean(s.pinned), uses: 1, score: s.pinned ? 85 : 70, prompt: t.text,
      }})));
    }}
    return cat ? list.filter(p => p.category === cat) : list;
  }}
  if (u.pathname === '/api/commands') {{
    const status = (u.searchParams.get('status') || '').toLowerCase();
    const q = (u.searchParams.get('q') || '').trim().toLowerCase();
    let base = DEMO.commands || {{ total_executions: 0, unique_commands: 0, failed_executions: 0, commands: [] }};
    if (DEMO._dirty) {{
      const grouped = new Map();
      let totalRuns = 0, failedRuns = 0;
      for (const s of DEMO.sessions) {{
        for (const t of (s.turns || [])) {{
          for (const tc of (t.tool_calls || [])) {{
            const cmd = String(tc.command || (tc.kind === 'shell' ? tc.arguments_preview : '') || '').replace(/\\s+/g, ' ').trim();
            if (!cmd) continue;
            totalRuns += 1;
            const isErr = Boolean(tc.is_error);
            if (isErr) failedRuns += 1;
            let slot = grouped.get(cmd);
            if (!slot) {{
              slot = {{ command: cmd.slice(0, 360), runs: 0, ok_runs: 0, error_runs: 0, agents: new Set(), projects: new Set(), last_seen: t.timestamp || s.updated_at || '', last_session_id: s.id, last_turn_index: t.index, last_error_preview: '' }};
              grouped.set(cmd, slot);
            }}
            slot.runs += 1;
            if (isErr) {{ slot.error_runs += 1; if (!slot.last_error_preview && tc.output_preview) slot.last_error_preview = String(tc.output_preview).slice(0, 160); }}
            else slot.ok_runs += 1;
            slot.agents.add(s.agent);
            if (s.project) slot.projects.add(s.project);
          }}
        }}
      }}
      const built = Array.from(grouped.values()).map(v => ({{
        ...v,
        success_rate: v.runs ? v.ok_runs / v.runs : 0,
        agents: Array.from(v.agents).sort(),
        projects: Array.from(v.projects).sort(),
      }})).sort((a, b) => b.runs - a.runs);
      base = {{ total_executions: totalRuns, unique_commands: built.length, failed_executions: failedRuns, commands: built }};
    }}
    let list = (base.commands || []).slice();
    if (status === 'failed') list = list.filter(c => (c.error_runs || 0) > 0);
    if (status === 'succeeded') list = list.filter(c => (c.ok_runs || 0) > 0);
    if (q) list = list.filter(c => `${{c.command}} ${{(c.projects||[]).join(' ')}} ${{(c.agents||[]).join(' ')}}`.toLowerCase().includes(q));
    return {{ ...base, unique_commands: list.length, commands: list }};
  }}
  if (u.pathname === '/api/tools') {{
    const since = u.searchParams.get('since') || '';
    if (!since && !DEMO._dirty && DEMO.tools) return DEMO.tools;
    const cutoff = demoSinceCutoff(since);
    const rows = DEMO.sessions.filter(s => !cutoff || String(s.updated_at || '') >= cutoff);
    const byKind = {{}}, byTool = {{}};
    let totalCalls = 0, totalErrors = 0;
    for (const s of rows) {{
      for (const t of (s.turns || [])) {{
        for (const tc of (t.tool_calls || [])) {{
          const nm = tc.name || 'unknown';
          const kd = tc.kind || 'other';
          const err = Boolean(tc.is_error);
          totalCalls += 1; if (err) totalErrors += 1;
          const ks = byKind[kd] || (byKind[kd] = {{ kind: kd, calls: 0, errors: 0 }});
          ks.calls += 1; if (err) ks.errors += 1;
          const ts = byTool[nm] || (byTool[nm] = {{ name: nm, kind: kd, calls: 0, errors: 0, agents: [], last_error_session_id: '', last_error_turn_index: null }});
          ts.calls += 1; if (!ts.agents.includes(s.agent)) ts.agents.push(s.agent);
          if (err) {{ ts.errors += 1; if (!ts.last_error_session_id) {{ ts.last_error_session_id = s.id; ts.last_error_turn_index = t.index; }} }}
        }}
      }}
    }}
    return {{
      total_calls: totalCalls, total_errors: totalErrors,
      error_rate: totalCalls ? totalErrors / totalCalls : 0,
      unique_tools: Object.keys(byTool).length,
      by_kind: Object.values(byKind).map(k => ({{ ...k, share: totalCalls ? k.calls / totalCalls : 0, error_rate: k.calls ? k.errors / k.calls : 0 }})).sort((a, b) => b.calls - a.calls),
      by_mcp_server: [],
      tools: Object.values(byTool).map(t => ({{ ...t, error_rate: t.calls ? t.errors / t.calls : 0 }})).sort((a, b) => b.calls - a.calls).slice(0, 12),
    }};
  }}
  if (u.pathname === '/api/projects') {{
    const since = u.searchParams.get('since') || '';
    const sortBy = u.searchParams.get('sort') || 'cost';
    const cutoff = demoSinceCutoff(since);
    let items;
    if (!since && !DEMO._dirty && Array.isArray(DEMO.projects)) {{
      items = DEMO.projects.map(p => ({{ ...p }}));
    }} else {{
      const rows = DEMO.sessions.filter(s => !cutoff || String(s.updated_at || '') >= cutoff);
      const byP = {{}};
      for (const s of rows) {{
        const proj = s.project || '(unknown)';
        const slot = byP[proj] || (byP[proj] = {{
          project: proj, sessions: 0, turns: 0, tool_calls: 0, errors: 0,
          total_tokens: 0, _cacheDenom: 0, _cacheRead: 0,
          estimated_cost_usd: 0, cache_savings_usd: 0, agents: new Set(),
          models: {{}}, files: new Set(), last_active: '',
        }});
        const uObj = s.usage || {{}};
        slot.sessions += 1;
        slot.turns += Number(s.turn_count || 0);
        slot.tool_calls += Number(s.tool_call_count || 0);
        slot.errors += Number(s.error_count || 0);
        slot.total_tokens += Number(uObj.total_tokens || 0);
        slot._cacheRead += Number(uObj.cache_read_tokens || 0);
        slot._cacheDenom += Number(uObj.input_tokens || 0) + Number(uObj.cache_read_tokens || 0) + Number(uObj.cache_write_tokens || 0);
        slot.estimated_cost_usd += Number(s.estimated_cost_usd || 0);
        slot.cache_savings_usd += Number(s.cache_savings_usd || 0);
        if (s.agent) slot.agents.add(s.agent);
        if (s.model) slot.models[s.model] = (slot.models[s.model] || 0) + 1;
        for (const f of (s.files_edited || [])) slot.files.add(f);
        if ((s.updated_at || '') > slot.last_active) slot.last_active = s.updated_at || '';
      }}
      items = Object.values(byP).map(sl => ({{
        project: sl.project,
        sessions: sl.sessions,
        turns: sl.turns,
        tool_calls: sl.tool_calls,
        errors: sl.errors,
        total_tokens: sl.total_tokens,
        cache_hit_ratio: sl._cacheDenom ? sl._cacheRead / sl._cacheDenom : 0,
        estimated_cost_usd: Number(sl.estimated_cost_usd.toFixed(4)),
        cache_savings_usd: Number(sl.cache_savings_usd.toFixed(4)),
        agents: Array.from(sl.agents).sort(),
        top_model: Object.entries(sl.models).sort((a, b) => b[1] - a[1])[0]?.[0] || '',
        files_edited_count: sl.files.size,
        last_active: sl.last_active,
      }}));
    }}
    const sorters = {{
      tokens: (a, b) => b.total_tokens - a.total_tokens || b.estimated_cost_usd - a.estimated_cost_usd,
      sessions: (a, b) => b.sessions - a.sessions || b.estimated_cost_usd - a.estimated_cost_usd,
      recent: (a, b) => String(b.last_active || '').localeCompare(String(a.last_active || '')),
      errors: (a, b) => b.errors - a.errors || b.estimated_cost_usd - a.estimated_cost_usd,
      savings: (a, b) => b.cache_savings_usd - a.cache_savings_usd || b.total_tokens - a.total_tokens,
      cost: (a, b) => b.estimated_cost_usd - a.estimated_cost_usd || b.sessions - a.sessions,
    }};
    items.sort(sorters[sortBy] || sorters.cost);
    return items.slice(0, Number(u.searchParams.get('limit') || 30));
  }}
  if (u.pathname === '/api/whatif') {{
    const since = u.searchParams.get('since') || '';
    if (!since && !DEMO._dirty && DEMO.whatif) return DEMO.whatif;
    const cutoff = demoSinceCutoff(since);
    const rows = DEMO.sessions.filter(s => !cutoff || String(s.updated_at || '') >= cutoff);
    const rates = [
      ['deepseek', 'DeepSeek V3', 0.27, 1.1, 0.07, 0.27],
      ['gpt-5-mini', 'GPT-5 mini', 0.25, 2.0, 0.025, 0.25],
      ['gemini-3-flash', 'Gemini 3 Flash', 0.3, 2.5, 0.075, 0.3],
      ['deepseek-r1', 'DeepSeek R1', 0.55, 2.19, 0.14, 0.55],
      ['claude-haiku-4', 'Claude Haiku 4', 1.0, 5.0, 0.1, 1.25],
      ['gpt-5', 'GPT-5', 1.25, 10.0, 0.125, 1.25],
      ['gemini-3', 'Gemini 3 Pro', 1.25, 10.0, 0.31, 1.25],
      ['claude-sonnet-4', 'Claude Sonnet 4', 3.0, 15.0, 0.3, 3.75],
      ['claude-opus-4', 'Claude Opus 4', 15.0, 75.0, 1.5, 18.75],
    ];
    let inp = 0, out = 0, cr = 0, cw = 0, actual = 0;
    for (const s of rows) {{
      const uu = s.usage || {{}};
      inp += Number(uu.input_tokens || 0);
      out += Number(uu.output_tokens || 0);
      cr += Number(uu.cache_read_tokens || 0);
      cw += Number(uu.cache_write_tokens || 0);
      actual += Number(s.estimated_cost_usd || 0);
    }}
    const scenarios = rates.map(([m, label, ip, op, cp, wp]) => {{
      const sim = (inp / 1e6) * ip + (out / 1e6) * op + (cr / 1e6) * cp + (cw / 1e6) * wp;
      const sav = (cr / 1e6) * Math.max(0, ip - cp);
      const d = sim - actual;
      return {{
        model: m, label,
        simulated_cost_usd: Number(sim.toFixed(4)),
        delta_usd: Number(d.toFixed(4)),
        delta_pct: actual > 1e-9 ? Number(((d / actual) * 100).toFixed(1)) : 0,
        cache_savings_usd: Number(sav.toFixed(4)),
      }};
    }}).sort((a, b) => a.simulated_cost_usd - b.simulated_cost_usd);
    const tot = inp + out + cr + cw;
    const denom = inp + cr + cw;
    return {{
      session_count: rows.length,
      actual_cost_usd: Number(actual.toFixed(4)),
      usage: {{ total_tokens: tot, cache_hit_ratio: denom ? cr / denom : 0 }},
      scenarios,
    }};
  }}
  if (u.pathname === '/api/digest') {{
    const fmt = u.searchParams.get('format') || 'markdown';
    return {{ formatted: (DEMO.digest && DEMO.digest[fmt]) || '' }};
  }}
  if (u.pathname === '/api/distill') {{
    const proj = u.searchParams.get('project') || Object.keys(DEMO.distills || {{}})[0] || '';
    return {{ project: proj, content: (DEMO.distills && DEMO.distills[proj]) || 'No distilled memory.' }};
  }}
  if (u.pathname === '/api/blame') {{
    const fq = (u.searchParams.get('file') || '').toLowerCase();
    for (const [k, v] of Object.entries(DEMO.blames || {{}})) {{
      if (k.toLowerCase() === fq || k.toLowerCase().includes(fq)) return v;
    }}
    return {{ query: fq, total_matches: 0, matches: [] }};
  }}
  if (u.pathname === '/api/compare') {{
    const l = DEMO.sessions.find(s => s.id === u.searchParams.get('left'));
    const r = DEMO.sessions.find(s => s.id === u.searchParams.get('right'));
    if (!l || !r) throw new Error('Not found');
    const le = new Set(l.files_edited || []), re = new Set(r.files_edited || []);
    return {{
      left: {{ ...l, total_tokens: l.usage.total_tokens, cache_hit_ratio: l.usage.cache_hit_ratio, efficiency_grade: l.diagnostics?.grade || 'A', efficiency_score: l.diagnostics?.score ?? 100 }},
      right: {{ ...r, total_tokens: r.usage.total_tokens, cache_hit_ratio: r.usage.cache_hit_ratio, efficiency_grade: r.diagnostics?.grade || 'A', efficiency_score: r.diagnostics?.score ?? 100 }},
      delta: {{
        turns: r.turn_count - l.turn_count,
        tool_calls: r.tool_call_count - l.tool_call_count,
        errors: r.error_count - l.error_count,
        total_tokens: r.usage.total_tokens - l.usage.total_tokens,
        cache_hit_ratio: (r.usage.cache_hit_ratio || 0) - (l.usage.cache_hit_ratio || 0),
        estimated_cost_usd: (r.estimated_cost_usd || 0) - (l.estimated_cost_usd || 0),
        efficiency_score: (r.diagnostics?.score ?? 100) - (l.diagnostics?.score ?? 100),
      }},
      files: {{
        shared_edited: [...le].filter(x => re.has(x)),
        only_left_edited: [...le].filter(x => !re.has(x)),
        only_right_edited: [...re].filter(x => !le.has(x)),
      }},
    }};
  }}
  if (u.pathname === '/api/sessions') {{
    const ag = u.searchParams.get('agent') || '';
    const since = u.searchParams.get('since') || '';
    const hasErr = ['1', 'true', 'yes'].includes(u.searchParams.get('has_errors') || '');
    const pinnedOnly = ['1', 'true', 'yes'].includes(u.searchParams.get('pinned') || '');
    const tagQ = normalizeClientTag(u.searchParams.get('tag') || '');
    const cutoff = demoSinceCutoff(since);
    return DEMO.sessions
      .filter(s => (!ag || s.agent === ag) && (!hasErr || (s.error_count || 0) > 0) && (!pinnedOnly || Boolean(s.pinned)) && (!tagQ || (s.tags || []).includes(tagQ)) && (!cutoff || String(s.updated_at || '') >= cutoff))
      .slice()
      .sort((a, b) => (Number(Boolean(b.pinned)) - Number(Boolean(a.pinned))) || String(b.updated_at || '').localeCompare(String(a.updated_at || '')))
      .map(({{turns, commands_run, ...summary}}) => summary);
  }}
  if (u.pathname === '/api/search') {{
    const qRaw = (u.searchParams.get('q') || '').trim();
    const q = qRaw.toLowerCase();
    const ag = u.searchParams.get('agent') || '';
    const pr = (u.searchParams.get('project') || '').trim().toLowerCase();
    const since = u.searchParams.get('since') || '';
    const useRegex = ['1', 'true', 'yes'].includes(u.searchParams.get('regex') || '');
    const cutoff = demoSinceCutoff(since);
    let rx = null;
    if (useRegex && qRaw) {{
      try {{ rx = new RegExp(qRaw, 'i'); }} catch (e) {{ throw new Error('Invalid regex: ' + e.message); }}
    }}
    const hits = [];
    for (const s of DEMO.sessions) {{
      if (ag && s.agent !== ag) continue;
      if (pr && String(s.project || '').toLowerCase() !== pr) continue;
      if (cutoff && String(s.updated_at || '') < cutoff) continue;
      for (const t of s.turns) {{
        const blob = [t.text, ...(t.tool_calls||[]).map(c => c.name+' '+c.arguments_preview+' '+c.output_preview)].join(' ');
        let idx = -1, mLen = q.length;
        if (rx) {{
          const m = rx.exec(blob);
          if (m && m[0].length > 0) {{ idx = m.index; mLen = m[0].length; }}
        }} else {{
          idx = blob.toLowerCase().indexOf(q);
        }}
        if (idx >= 0) {{
          const start = Math.max(0, idx - 65);
          const end = Math.min(blob.length, idx + mLen + 75);
          const piece = blob.slice(start, end);
          const rel = idx - start;
          const snip = (start > 0 ? '… ' : '') + piece.slice(0, rel) + '[[' + piece.slice(rel, rel + mLen) + ']]' + piece.slice(rel + mLen) + (end < blob.length ? ' …' : '');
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
  const m = u.pathname.match(/^\\/api\\/sessions\\/([^/]+)(\\/handoff|\\/pr-notes)?$/);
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
    if (m[2] === '/pr-notes') {{
      const collapsible = ['1', 'true', 'yes'].includes(u.searchParams.get('collapsible') || '');
      return {{ session_id: sid, markdown: buildClientPrNotes(sess, collapsible) }};
    }}
    return sess;
  }}
  throw new Error('Unknown demo path: ' + path);
}}

function demoSinceCutoff(since) {{
  if (!since || !DEMO || !DEMO.sessions || !DEMO.sessions.length) return '';
  const m = String(since).trim().toLowerCase().match(/^(\\d+)([hdw])$/);
  if (!m) return since;
  const mult = m[2] === 'h' ? 3600e3 : m[2] === 'd' ? 86400e3 : 7 * 86400e3;
  const maxMs = Math.max(...DEMO.sessions.map(s => Date.parse(s.updated_at || '') || 0));
  if (!maxMs) return '';
  return new Date(maxMs - Number(m[1]) * mult).toISOString();
}}

function renderProjectOptions() {{
  const sel = document.getElementById('project-select');
  if (!sel) return;
  const counts = {{}};
  for (const s of state.sessions) {{
    const p = s.project || '(unknown)';
    counts[p] = (counts[p] || 0) + 1;
  }}
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const cur = state.projectFilter;
  sel.innerHTML = [
    `<option value="">All projects (${{entries.length}})</option>`,
    ...entries.map(([p, c]) => `<option value="${{esc(p)}}">${{esc(p)}} (${{c}})</option>`),
  ].join('');
  if (cur && counts[cur]) sel.value = cur;
  else {{ state.projectFilter = ''; sel.value = ''; }}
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
    const visible = state.sessions
      .filter(s => (!state.agentFilter || s.agent === state.agentFilter) && (!state.projectFilter || (s.project || '(unknown)') === state.projectFilter) && (!state.errorsOnly || (s.error_count || 0) > 0) && (!state.pinnedOnly || Boolean(s.pinned)) && (!state.tagFilter || (s.tags || []).includes(state.tagFilter)))
      .slice()
      .sort((a, b) => {{
        if (state.sortBy === 'cost') return (b.estimated_cost_usd || 0) - (a.estimated_cost_usd || 0);
        if (state.sortBy === 'tokens') return ((b.usage?.total_tokens) || 0) - ((a.usage?.total_tokens) || 0);
        if (state.sortBy === 'errors') return (b.error_count || 0) - (a.error_count || 0);
        return (Number(Boolean(b.pinned)) - Number(Boolean(a.pinned))) || String(b.updated_at || '').localeCompare(String(a.updated_at || ''));
      }});
    countEl.textContent = `${{visible.length}} session(s)`;
    if (!visible.length) {{
      listEl.innerHTML = '<div class="empty" style="padding:28px">No sessions found.</div>';
      return;
    }}
    listEl.innerHTML = visible.map(s => `
      <div class="s-item ${{state.selectedId === s.id ? 'active' : ''}}" data-id="${{esc(s.id)}}">
        <div class="s-row1">
          ${{s.pinned ? '<span class="pin-star" title="Pinned">★</span>' : ''}}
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
        ${{(s.tags && s.tags.length) ? `<div class="s-tags">${{s.tags.slice(0, 4).map(t => `<span class="s-tag-chip ${{state.tagFilter === t ? 'active' : ''}}" data-filter-tag="${{esc(t)}}" title="Filter sessions by #${{esc(t)}}">#${{esc(t)}}</span>`).join('')}}</div>` : ''}}
      </div>`).join('');
  }}
  listEl.querySelectorAll('[data-filter-tag]').forEach(chip => chip.addEventListener('click', async e => {{
    e.stopPropagation();
    await toggleTagFilter(chip.dataset.filterTag);
  }}));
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
      <g class="wf-bar" data-wf-turn="${{p.idx}}">
        <title>Turn #${{p.idx+1}}: ${{fmtTok(p.total)}} tok (${{fmtTok(p.cached)}} cache read) — click to jump</title>
        <rect x="${{x.toFixed(1)}}" y="${{(62 - hTot).toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{hTot.toFixed(1)}}" rx="2" fill="var(--accent)" opacity="0.85" />
        ${{hCache > 0 ? `<rect x="${{x.toFixed(1)}}" y="${{(62 - hCache).toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{hCache.toFixed(1)}}" rx="2" fill="var(--ok)" opacity="0.9" />` : ''}}
      </g>`;
  }}).join('');
  return `
    <div class="chart-card">
      <div class="chart-head">
        <span>Turn-by-Turn Token & Cache Waterfall (Peak: ${{fmtTok(maxVal)}} · click bar to jump)</span>
        <span><span style="color:var(--accent)">■</span> Total &nbsp;<span style="color:var(--ok)">■</span> Cache Read</span>
      </div>
      <svg class="chart-svg" viewBox="0 0 ${{w}} 66" preserveAspectRatio="none">${{bars}}</svg>
    </div>`;
}}

function renderTurnMarkdown(raw) {{
  if (!raw) return '';
  const parts = String(raw).split(/(```[a-zA-Z0-9_-]*\\n[\\s\\S]*?```)/g);
  return '<div class="turn-md">' + parts.map(part => {{
    if (!part) return '';
    const cm = part.match(/^```([a-zA-Z0-9_-]*)\\n([\\s\\S]*?)```$/);
    if (cm) {{
      const lang = cm[1] || 'text';
      const code = cm[2].replace(/\\n$/, '');
      return `<div class="code-block"><div class="code-head"><span>${{esc(lang)}}</span><button type="button" class="code-copy">Copy</button></div><pre><code>${{esc(code)}}</code></pre></div>`;
    }}
    const safe = esc(part)
      .replace(/^###\\s+(.+)$/gm, '<h4>$1</h4>')
      .replace(/^##\\s+(.+)$/gm, '<h3>$1</h3>')
      .replace(/\\*\\*([^\\*\\n]+)\\*\\*/g, '<strong>$1</strong>')
      .replace(/`([^`\\n]+)`/g, '<code>$1</code>');
    return safe.split(/\\n\\n+/).filter(Boolean).map(p => p.startsWith('<h') ? p : `<p>${{p}}</p>`).join('');
  }}).join('') + '</div>';
}}

function buildClientPrNotes(sess, collapsible) {{
  const firstUser = (sess.turns || []).find(t => t.role === 'user' && t.text);
  const edited = sess.files_edited || [];
  const cmds = [];
  for (const t of (sess.turns || [])) {{
    for (const tc of (t.tool_calls || [])) {{
      if (tc.kind === 'shell' && tc.arguments_preview && !tc.is_error) cmds.push(tc.arguments_preview);
    }}
  }}
  const lines = [
    '## AI Context & Why (Generated by session-loom)',
    '',
    `- **Agent**: \\`${{sess.agent}}\\` (${{sess.model || 'n/a'}})${{sess.git_branch ? ' · **Branch**: `' + sess.git_branch + '`' : ''}}`,
    `- **Project**: \\`${{sess.project}}\\` · **Tokens**: ${{fmtTok(sess.usage?.total_tokens || 0)}} (cache hit ${{Math.round((sess.usage?.cache_hit_ratio || 0) * 100)}}%) · **Est. Cost**: $${{(sess.estimated_cost_usd || 0).toFixed(3)}}`,
    '',
    '### Intent / Why',
    `> ${{(firstUser?.text || sess.title || '').replace(/\\n/g, ' ').slice(0, 320)}}`,
  ];
  if (edited.length) {{
    lines.push('', '### Files Modified', ...edited.slice(0, 12).map(f => `- \\`${{f}}\\``));
  }}
  if (cmds.length) {{
    lines.push('', '### Verification Commands Run', ...[...new Set(cmds)].slice(0, 6).map(c => `- \\`${{c}}\\``));
  }}
  const body = lines.join('\\n');
  return collapsible ? `<details>\\n<summary>AI Context &amp; Why (${{sess.agent}} · ${{sess.turn_count}} turns)</summary>\\n\\n${{body}}\\n\\n</details>` : body;
}}

function buildTurnsHtml(s) {{
  const tq = (state.turnQuery || '').trim().toLowerCase();
  const filteredTurns = (s.turns || []).filter(t => {{
    if (state.turnFilter === 'user' && t.role !== 'user') return false;
    if (state.turnFilter === 'tools' && !(t.tool_calls || []).length) return false;
    if (state.turnFilter === 'errors' && !(t.tool_calls || []).some(tc => tc.is_error)) return false;
    if (tq) {{
      const blob = [t.text, t.thinking, ...(t.tool_calls || []).map(c => `${{c.name}} ${{c.arguments_preview}} ${{c.output_preview}}`)].join(' ').toLowerCase();
      if (!blob.includes(tq)) return false;
    }}
    return true;
  }});

  return filteredTurns.map(t => {{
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
          <span class="turn-meta">
            <span>${{[t.model, tokStr, fmtDate(t.timestamp)].filter(Boolean).map(esc).join(' · ')}}</span>
            <button type="button" class="turn-copy" data-copy-turn="${{t.index}}" title="Copy turn as clean Markdown">Copy</button>
          </span>
        </div>
        ${{t.text ? renderTurnMarkdown(t.text) : ''}}
        ${{thinkHtml}}
        ${{toolsHtml ? `<div class="tc-list">${{toolsHtml}}</div>` : ''}}
      </article>`;
  }}).join('');
}}

function bindTurnActions(container, s) {{
  container.querySelectorAll('[data-copy-turn]').forEach(btn => btn.addEventListener('click', async () => {{
    const idx = Number(btn.dataset.copyTurn);
    const t = (s.turns || []).find(x => x.index === idx);
    if (!t) return;
    const lines = [`### Turn #${{t.index + 1}} (${{t.role}})${{t.model ? ' · ' + t.model : ''}}`];
    if (t.text) lines.push('', t.text);
    for (const tc of (t.tool_calls || [])) {{
      lines.push('', `- **${{tc.name}}**${{tc.is_error ? ' [ERROR]' : ''}}: \\`${{tc.arguments_preview || ''}}\\``);
      if (tc.output_preview) lines.push('  ```text', '  ' + tc.output_preview, '  ```');
    }}
    await navigator.clipboard.writeText(lines.join('\\n'));
    btn.textContent = 'Copied ✓';
    setTimeout(() => btn.textContent = 'Copy', 1400);
  }}));
  container.querySelectorAll('.code-copy').forEach(btn => btn.addEventListener('click', async () => {{
    const code = btn.closest('.code-block')?.querySelector('pre code')?.textContent || '';
    if (!code) return;
    await navigator.clipboard.writeText(code);
    btn.textContent = 'Copied ✓';
    setTimeout(() => btn.textContent = 'Copy', 1400);
  }}));
}}

function renderSessionDetail() {{
  const pane = document.getElementById('main-pane');
  const s = state.selectedSession;
  if (!s) {{
    pane.innerHTML = '<div class="empty">Select a session from the left rail.</div>';
    return;
  }}
  const filesHtml = [
    ...(s.files_edited || []).map(f => `<button class="file-pill edited" data-blame="${{esc(f)}}" title="Click to trace why this file changed across all agents">✎ ${{esc(f)}}</button>`),
    ...(s.files_read || []).filter(f => !(s.files_edited||[]).includes(f)).slice(0, 8).map(f => `<button class="file-pill" data-blame="${{esc(f)}}" title="Click to trace sessions referencing this file">◦ ${{esc(f)}}</button>`),
  ].join('');
  const turnsHtml = buildTurnsHtml(s);

  pane.innerHTML = `
    <div class="detail-head">
      <div class="detail-top">
        <div class="detail-id-row">
          <span class="agent-tag" style="background:${{agentColor(s.agent)}}">${{esc(s.agent)}}</span>
          <span style="font-family:var(--mono);font-size:11.5px;color:var(--muted)">${{esc(s.id)}}</span>
        </div>
        <div class="detail-actions">
          <button class="btn ${{s.pinned ? 'pinned-btn' : ''}}" id="btn-pin-session" title="Pin / bookmark session (s)">${{s.pinned ? '★ Pinned' : '☆ Pin'}}</button>
          <button class="btn primary" id="btn-open-handoff" title="Generate auto-redacted cross-agent handoff brief (h)">Handoff (h)</button>
          <button class="btn" id="btn-open-pr-notes" title="Generate ready-to-paste GitHub PR 'Why' notes (p)">PR Notes (p)</button>
          <button class="btn" id="btn-copy-resume" title="Copy native resume or teleport command (r)">Resume (r)</button>
          <div class="export-wrap" id="export-menu-wrap">
            <button type="button" class="btn" id="btn-export-menu" aria-haspopup="menu" aria-expanded="false">Export ▾</button>
            <div class="export-menu" id="export-menu" role="menu">
              <button type="button" class="export-opt" id="btn-export-html" role="menuitem">Standalone HTML Replay <span>.html · e</span></button>
              <button type="button" class="export-opt" id="btn-export-md" role="menuitem">Obsidian Markdown <span>.md</span></button>
              <button type="button" class="export-opt" id="btn-export-json" role="menuitem">Redacted JSON <span>.json</span></button>
              <button type="button" class="export-opt" id="btn-copy-deeplink" role="menuitem">Copy Deep Link <span>#url</span></button>
            </div>
          </div>
        </div>
      </div>
      <h1 class="detail-title">${{esc(s.title)}}</h1>
      <div class="detail-sub">
        <span>Project: <strong>${{esc(s.project)}}</strong></span>
        ${{s.git_branch ? `<span>Branch: <strong>${{esc(s.git_branch)}}</strong></span>` : ''}}
        ${{s.model ? `<span>Model: <strong>${{esc(s.model)}}</strong></span>` : ''}}
        ${{s.cwd ? `<span>CWD: ${{esc(s.cwd)}}</span>` : ''}}
      </div>
      <div class="kpi-grid">
        <div class="kpi"><div class="k">Turns</div><div class="v">${{s.turn_count}}</div></div>
        <div class="kpi"><div class="k">Tool Calls</div><div class="v">${{s.tool_call_count}}</div></div>
        <div class="kpi"><div class="k">Total Tokens</div><div class="v">${{fmtTok(s.usage.total_tokens)}}</div></div>
        <div class="kpi"><div class="k">Cache Hit</div><div class="v">${{Math.round((s.usage.cache_hit_ratio||0)*100)}}%</div></div>
        <div class="kpi"><div class="k">Est. API Cost</div><div class="v">$${{(s.estimated_cost_usd||0).toFixed(3)}}</div></div>
        <div class="kpi"><div class="k">Cache Saved</div><div class="v" style="color:var(--ok)">$${{(s.cache_savings_usd||0).toFixed(3)}}</div></div>
        ${{s.diagnostics ? `<div class="kpi"><div class="k">Efficiency</div><div class="v" style="color:${{s.diagnostics.grade==='A'?'var(--ok)':s.diagnostics.grade==='B'?'var(--accent)':'var(--warn)'}}">${{esc(s.diagnostics.grade)}} · ${{s.diagnostics.score}}</div></div>` : ''}}
      </div>
      ${{s.diagnostics && s.diagnostics.findings && s.diagnostics.findings.length ? `<div class="chart-card" style="border-color:rgba(245,158,11,0.45)"><div class="chart-head"><span style="color:var(--warn);font-weight:700">Friction Radar (${{s.diagnostics.findings.length}} finding${{s.diagnostics.findings.length>1?'s':''}})</span><span>Grade ${{esc(s.diagnostics.grade)}} (${{s.diagnostics.score}}/100)</span></div>${{s.diagnostics.findings.map(f => `<div style="font-size:12px;margin-top:4px"><strong style="color:${{f.severity==='high'?'var(--err)':'var(--warn)'}}">${{esc(f.title)}}</strong> — <span style="color:var(--text-2)">${{esc(f.detail)}}</span></div>`).join('')}}</div>` : ''}}
      ${{renderTokenWaterfall(s.turns || [])}}
      ${{filesHtml ? `<div class="files-strip"><span class="files-label">Files (click for cross-agent blame):</span>${{filesHtml}}</div>` : ''}}
      <div class="annot-bar">
        <span class="files-label">Tags:</span>
        ${{(s.tags || []).map(t => `<span class="annot-tag"><span data-filter-tag="${{esc(t)}}" style="cursor:pointer" title="Filter sidebar by #${{esc(t)}}">#${{esc(t)}}</span><button type="button" data-rm-tag="${{esc(t)}}" title="Remove tag">×</button></span>`).join('')}}
        <input id="tag-add-input" class="annot-input" type="text" placeholder="+ add tag" title="Type a tag and press Enter" />
        <input id="session-note-input" class="note-input" type="text" placeholder="Personal note (survives re-sync)…" value="${{esc(s.note || '')}}" />
        <span id="annot-saved-msg" style="font-size:11px;color:var(--ok);font-family:var(--mono);display:none">Saved ✓</span>
      </div>
      <div class="detail-bar">
        <button class="tab-btn ${{state.turnFilter==='all'?'active':''}}" data-tf="all">All Turns (${{s.turn_count}})</button>
        <button class="tab-btn ${{state.turnFilter==='user'?'active':''}}" data-tf="user">User Prompts</button>
        <button class="tab-btn ${{state.turnFilter==='tools'?'active':''}}" data-tf="tools">With Tools</button>
        <button class="tab-btn ${{state.turnFilter==='errors'?'active':''}}" data-tf="errors">Errors (${{s.error_count}})</button>
        <button type="button" class="btn" id="btn-toggle-details" style="margin-left:auto;padding:4px 9px;font-size:11.5px" title="Expand or collapse all thinking and tool call details in this session">Expand Details</button>
        <input id="turn-find-input" class="filter-ctrl" type="search" placeholder="Find in turns…" value="${{esc(state.turnQuery)}}" style="min-width:155px;padding:4px 8px;font-size:12px" />
      </div>
    </div>
    <div id="turns-container">${{turnsHtml || '<div class="empty">No turns match this filter.</div>'}}</div>
  `;

  const turnsBox = document.getElementById('turns-container');
  bindTurnActions(turnsBox, s);
  document.getElementById('turn-find-input').addEventListener('input', e => {{
    state.turnQuery = e.target.value;
    turnsBox.innerHTML = buildTurnsHtml(s) || '<div class="empty">No turns match this filter.</div>';
    bindTurnActions(turnsBox, s);
  }});
  pane.querySelectorAll('.tab-btn').forEach(b => b.addEventListener('click', () => {{
    state.turnFilter = b.dataset.tf;
    renderSessionDetail();
  }}));
  pane.querySelectorAll('[data-blame]').forEach(b => b.addEventListener('click', () => {{
    openBlameModal(b.dataset.blame);
  }}));
  pane.querySelectorAll('[data-wf-turn]').forEach(g => g.addEventListener('click', () => {{
    const idx = Number(g.dataset.wfTurn);
    state.highlightTurn = idx;
    if (!document.getElementById('turn-' + idx)) {{
      state.turnFilter = 'all';
      state.turnQuery = '';
    }}
    renderSessionDetail();
  }}));
  document.getElementById('btn-pin-session').addEventListener('click', async () => {{
    const updated = await saveSessionAnnotation(s.id, {{ pinned: !s.pinned }});
    if (!updated) return;
    s.pinned = updated.pinned;
    const row = state.sessions.find(x => x.id === s.id);
    if (row) row.pinned = updated.pinned;
    renderList();
    renderSessionDetail();
  }});
  pane.querySelectorAll('[data-filter-tag]').forEach(el => el.addEventListener('click', async () => {{
    await toggleTagFilter(el.dataset.filterTag);
  }}));
  pane.querySelectorAll('[data-rm-tag]').forEach(btn => btn.addEventListener('click', async () => {{
    const updated = await saveSessionAnnotation(s.id, {{ remove_tags: [btn.dataset.rmTag] }});
    if (!updated) return;
    s.tags = updated.tags;
    const row = state.sessions.find(x => x.id === s.id);
    if (row) row.tags = updated.tags;
    renderList();
    renderSessionDetail();
  }}));
  const tagInp = document.getElementById('tag-add-input');
  tagInp.addEventListener('keydown', async e => {{
    if (e.key !== 'Enter') return;
    e.preventDefault();
    const val = tagInp.value.trim();
    if (!val) return;
    const updated = await saveSessionAnnotation(s.id, {{ add_tags: val.split(/[\\s,]+/).filter(Boolean) }});
    if (!updated) return;
    s.tags = updated.tags;
    const row = state.sessions.find(x => x.id === s.id);
    if (row) row.tags = updated.tags;
    renderList();
    renderSessionDetail();
  }});
  const noteInp = document.getElementById('session-note-input');
  let lastSavedNote = s.note || '';
  const commitNote = async () => {{
    const cur = noteInp.value.trim();
    if (cur === lastSavedNote) return;
    const updated = await saveSessionAnnotation(s.id, {{ note: cur }});
    if (!updated) return;
    lastSavedNote = updated.note;
    s.note = updated.note;
    const row = state.sessions.find(x => x.id === s.id);
    if (row) row.note = updated.note;
    const msg = document.getElementById('annot-saved-msg');
    if (msg) {{ msg.style.display = 'inline'; setTimeout(() => msg.style.display = 'none', 1200); }}
  }};
  noteInp.addEventListener('blur', commitNote);
  noteInp.addEventListener('keydown', e => {{ if (e.key === 'Enter') {{ e.preventDefault(); noteInp.blur(); }} }});
  document.getElementById('btn-open-handoff').addEventListener('click', openHandoffModal);
  document.getElementById('btn-open-pr-notes').addEventListener('click', openPrNotesModal);
  document.getElementById('btn-copy-resume').addEventListener('click', copyResumeCommand);
  const expBtn = document.getElementById('btn-export-menu');
  const expMenu = document.getElementById('export-menu');
  const closeExpMenu = () => {{
    if (expMenu) expMenu.classList.remove('open');
    if (expBtn) expBtn.setAttribute('aria-expanded', 'false');
  }};
  if (expBtn && expMenu) {{
    expBtn.addEventListener('click', e => {{
      e.stopPropagation();
      const willOpen = !expMenu.classList.contains('open');
      expMenu.classList.toggle('open', willOpen);
      expBtn.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
    }});
  }}
  document.getElementById('btn-export-html').addEventListener('click', () => {{ closeExpMenu(); downloadReplayHtml(); }});
  document.getElementById('btn-export-md').addEventListener('click', () => {{ closeExpMenu(); downloadMarkdown(); }});
  document.getElementById('btn-export-json').addEventListener('click', () => {{ closeExpMenu(); downloadJson(); }});
  const dlBtn = document.getElementById('btn-copy-deeplink');
  if (dlBtn) dlBtn.addEventListener('click', () => {{
    closeExpMenu();
    if (navigator.clipboard) navigator.clipboard.writeText(window.location.href).catch(() => {{}});
    if (expBtn) {{
      const prev = expBtn.textContent;
      expBtn.textContent = 'Link Copied ✓';
      setTimeout(() => {{ expBtn.textContent = prev; }}, 1400);
    }}
  }});
  const toggleDetBtn = document.getElementById('btn-toggle-details');
  if (toggleDetBtn) {{
    let expandedAll = false;
    toggleDetBtn.addEventListener('click', () => {{
      expandedAll = !expandedAll;
      turnsBox.querySelectorAll('details').forEach(d => {{ d.open = expandedAll; }});
      toggleDetBtn.textContent = expandedAll ? 'Collapse Details' : 'Expand Details';
    }});
  }}

  if (state.highlightTurn !== null) {{
    const target = document.getElementById('turn-' + state.highlightTurn);
    if (target) target.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
  }}
}}

function renderActivityHeatmap(days, activeDays, longestStreak) {{
  const map = new Map();
  let maxSess = 1;
  let latestDay = '';
  for (const d of (days || [])) {{
    if (!d || !d.day) continue;
    map.set(d.day, d);
    if ((d.sessions || 0) > maxSess) maxSess = d.sessions;
    if (d.day > latestDay) latestDay = d.day;
  }}
  const anchor = latestDay ? new Date(latestDay + 'T00:00:00Z') : new Date();
  const dow = (anchor.getUTCDay() + 6) % 7; // Mon=0..Sun=6
  const endSun = new Date(anchor.getTime() + (6 - dow) * 86400000);
  const weeks = 20;
  const startMon = new Date(endSun.getTime() - (weeks * 7 - 1) * 86400000);
  const isLight = document.documentElement.dataset.theme === 'light';
  const palette = isLight
    ? ['#ebe6dd', '#bbf7d0', '#4ade80', '#16a34a', '#15803d']
    : ['#1c232e', '#163d2d', '#1f6f4a', '#2ea068', '#56d38c'];
  const cell = 13, gap = 3, ox = 24, oy = 6;
  const svgW = ox + weeks * (cell + gap) + 6;
  const svgH = oy + 7 * (cell + gap) + 6;
  const rects = [];
  for (let w = 0; w < weeks; w++) {{
    for (let d = 0; d < 7; d++) {{
      const cur = new Date(startMon.getTime() + (w * 7 + d) * 86400000);
      const iso = cur.toISOString().slice(0, 10);
      const rec = map.get(iso);
      const cnt = rec ? (rec.sessions || 0) : 0;
      let lvl = 0;
      if (cnt > 0) {{
        const ratio = cnt / maxSess;
        lvl = maxSess <= 1 ? 3 : (ratio <= 0.25 ? 1 : (ratio <= 0.5 ? 2 : (ratio <= 0.75 ? 3 : 4)));
      }}
      const x = ox + w * (cell + gap);
      const y = oy + d * (cell + gap);
      const tip = rec
        ? `${{iso}}: ${{cnt}} session(s) · ${{fmtTok(rec.total_tokens || 0)}} tok · $${{(rec.estimated_cost_usd || 0).toFixed(2)}}`
        : `${{iso}}: 0 sessions`;
      const cls = cnt > 0 ? ' style="cursor:pointer"' : '';
      const attr = cnt > 0 ? ` data-hm-day="${{iso}}"` : '';
      rects.push(`<rect x="${{x}}" y="${{y}}" width="${{cell}}" height="${{cell}}" rx="2.5" fill="${{palette[lvl]}}"${{attr}}${{cls}}><title>${{esc(tip)}}</title></rect>`);
    }}
  }}
  const dayLbls = [[0, 'M'], [2, 'W'], [4, 'F']].map(([r, l]) =>
    `<text x="${{ox - 6}}" y="${{oy + r * (cell + gap) + 10}}" text-anchor="end" fill="var(--muted)" font-size="9.5" font-family="var(--mono)">${{l}}</text>`
  ).join('');
  return `
    <div class="card" id="heatmap-card" style="margin-bottom:14px">
      <div class="chart-head" style="margin-bottom:8px">
        <span style="font-weight:700;color:var(--text)">20-Week Multi-Agent Activity Heatmap (Click Any Active Day)</span>
        <span style="font-family:var(--mono);font-size:11.5px;color:var(--muted)">${{activeDays || 0}} active day${{(activeDays || 0) === 1 ? '' : 's'}} · ${{longestStreak || 0}}d longest streak</span>
      </div>
      <svg style="display:block;width:100%;max-width:680px;height:auto" viewBox="0 0 ${{svgW}} ${{svgH}}" role="img" aria-label="20-week activity heatmap">
        ${{dayLbls}}
        ${{rects.join('')}}
      </svg>
    </div>`;
}}

function renderDailyTrend(days) {{
  if (!days || !days.length) return '';
  const maxCost = Math.max(0.001, ...days.map(d => d.estimated_cost_usd || 0));
  const maxTok = Math.max(1, ...days.map(d => d.total_tokens || 0));
  const w = 640, h = 92, padL = 8, padR = 8, padT = 10, padB = 18;
  const plotW = w - padL - padR, plotH = h - padT - padB;
  const step = plotW / Math.max(1, days.length);
  const bw = Math.max(6, Math.min(34, step * 0.62));
  const bars = days.map((d, i) => {{
    const cx = padL + i * step + step / 2;
    const bh = Math.max(3, ((d.total_tokens || 0) / maxTok) * plotH);
    const bx = cx - bw / 2;
    const by = padT + plotH - bh;
    return `<g><title>${{esc(d.day)}}: ${{d.sessions}} session(s) · ${{fmtTok(d.total_tokens || 0)}} tok · $${{(d.estimated_cost_usd || 0).toFixed(2)}}</title><rect x="${{bx.toFixed(1)}}" y="${{by.toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{bh.toFixed(1)}}" rx="3" fill="var(--accent)" opacity="0.72" /></g>`;
  }}).join('');
  const pts = days.map((d, i) => {{
    const cx = padL + i * step + step / 2;
    const cy = padT + plotH - Math.max(2, ((d.estimated_cost_usd || 0) / maxCost) * (plotH - 4));
    return `${{cx.toFixed(1)}},${{cy.toFixed(1)}}`;
  }}).join(' ');
  const dots = days.map((d, i) => {{
    const cx = padL + i * step + step / 2;
    const cy = padT + plotH - Math.max(2, ((d.estimated_cost_usd || 0) / maxCost) * (plotH - 4));
    return `<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="3" fill="var(--ok)"><title>${{esc(d.day)}}: $${{(d.estimated_cost_usd || 0).toFixed(2)}}</title></circle>`;
  }}).join('');
  const firstLbl = days[0].day.slice(5);
  const midLbl = days.length > 2 ? days[Math.floor(days.length / 2)].day.slice(5) : '';
  const lastLbl = days.length > 1 ? days[days.length - 1].day.slice(5) : '';
  const totalDayCost = days.reduce((acc, d) => acc + (d.estimated_cost_usd || 0), 0);
  return `
    <div class="card" style="margin-bottom:14px">
      <div class="chart-head" style="margin-bottom:8px">
        <span style="font-weight:700;color:var(--text)">Daily Token &amp; Spend Trend (${{days.length}} active day${{days.length > 1 ? 's' : ''}} · $${{totalDayCost.toFixed(2)}})</span>
        <span><span style="color:var(--accent)">■</span> Tokens &nbsp;<span style="color:var(--ok)">●</span> Est. Spend (USD)</span>
      </div>
      <svg class="trend-svg" viewBox="0 0 ${{w}} ${{h}}" preserveAspectRatio="none">
        <line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{w - padR}}" y2="${{padT + plotH}}" stroke="var(--border)" stroke-width="1" />
        ${{bars}}
        ${{days.length > 1 ? `<polyline fill="none" stroke="var(--ok)" stroke-width="2" points="${{pts}}" />` : ''}}
        ${{dots}}
        <text x="${{padL}}" y="${{h - 3}}" fill="var(--muted)" font-size="10" font-family="var(--mono)">${{esc(firstLbl)}}</text>
        ${{midLbl ? `<text x="${{(w / 2).toFixed(0)}}" y="${{h - 3}}" text-anchor="middle" fill="var(--muted)" font-size="10" font-family="var(--mono)">${{esc(midLbl)}}</text>` : ''}}
        ${{lastLbl ? `<text x="${{w - padR}}" y="${{h - 3}}" text-anchor="end" fill="var(--muted)" font-size="10" font-family="var(--mono)">${{esc(lastLbl)}}</text>` : ''}}
      </svg>
    </div>`;
}}

async function renderAnalytics() {{
  state.view = 'analytics';
  setUrlHash('#analytics');
  document.getElementById('btn-stats').classList.add('active');
  const sinceQ = state.analyticsSince ? `?since=${{encodeURIComponent(state.analyticsSince)}}` : '';
  const wasteQ = state.analyticsSince ? `?limit=6&since=${{encodeURIComponent(state.analyticsSince)}}` : '?limit=6';
  const projParams = new URLSearchParams({{ sort: state.analyticsProjectSort || 'cost', limit: '12' }});
  if (state.analyticsSince) projParams.set('since', state.analyticsSince);
  const [data, guard, waste, audit, toolsTel, projectsList, whatifRep] = await Promise.all([
    apiGet('/api/stats' + sinceQ),
    apiGet('/api/guard'),
    apiGet('/api/waste' + wasteQ),
    apiGet('/api/audit' + sinceQ),
    apiGet('/api/tools' + sinceQ),
    apiGet('/api/projects?' + projParams.toString()),
    apiGet('/api/whatif' + sinceQ),
  ]);
  state.stats = data;
  state.guard = guard;
  const pane = document.getElementById('main-pane');
  const maxAg = Math.max(1, ...(data.by_agent||[]).map(a => a.sessions));
  const maxPr = Math.max(1, ...(data.by_project||[]).map(p => p.sessions));
  const maxFile = Math.max(1, ...(data.top_edited_files||[]).map(f => f.sessions));
  const modelsList = (data.by_model || []).filter(m => m.model && m.model !== '(unknown)');
  const maxModelCost = Math.max(0.0001, ...modelsList.map(m => Number(m.estimated_cost_usd || 0)));
  const maxModelTok = Math.max(1, ...modelsList.map(m => Number(m.total_tokens || 0)));

  const shieldHtml = guard ? `
    <div class="shield-banner ${{guard.at_risk_default_30d ? '' : 'ok'}}">
      <div style="min-width:0;flex:1">
        <strong style="color:${{guard.at_risk_default_30d ? 'var(--warn)' : 'var(--ok)'}}">
          ${{guard.at_risk_default_30d ? '30-Day Silent Purge Shield: At Risk' : '30-Day Silent Purge Shield: Protected'}}
        </strong>
        <div style="font-size:12px;color:var(--text-2);margin-top:2px">${{esc(guard.recommendation)}}</div>
      </div>
      ${{!DEMO ? '<button class="btn primary" id="btn-archive-now">Archive All to Local Vault</button>' : ''}}
    </div>` : '';

  pane.innerHTML = `
    <div class="detail-head">
      <div class="detail-top">
        <div>
          <h1 class="detail-title">Cross-Agent Workspace Analytics</h1>
          <div class="detail-sub">Unified local telemetry across 16 AI coding agents. Click any project to distill AGENTS.md or any file for cross-agent blame.</div>
        </div>
        <div class="detail-bar" style="margin-bottom:0;display:flex;align-items:center;gap:6px;flex-wrap:wrap">
          ${{[['', 'All time'], ['24h', '24h'], ['7d', '7d'], ['30d', '30d']].map(([val, lbl]) => `<button type="button" class="tab-btn ${{state.analyticsSince===val?'active':''}}" data-an-since="${{val}}">${{lbl}}</button>`).join('')}}
          <button type="button" class="btn" id="btn-export-csv" title="Download auto-redacted per-session spend &amp; token ledger (.csv)">Export CSV</button>
          <button type="button" class="btn primary" id="btn-export-report" title="Download self-contained, Print-to-PDF ready HTML executive telemetry report">Export Report</button>
        </div>
      </div>
      <div class="kpi-grid">
        <div class="kpi"><div class="k">Sessions</div><div class="v">${{data.total_sessions}}</div></div>
        <div class="kpi"><div class="k">Total Turns</div><div class="v">${{fmtTok(data.total_turns)}}</div></div>
        <div class="kpi"><div class="k">Tool Calls</div><div class="v">${{fmtTok(data.total_tool_calls)}}</div></div>
        <div class="kpi"><div class="k">Total Tokens</div><div class="v">${{fmtTok(data.usage.total_tokens)}}</div></div>
        <div class="kpi"><div class="k">Cache Hit</div><div class="v">${{Math.round((data.usage.cache_hit_ratio||0)*100)}}%</div></div>
        <div class="kpi"><div class="k">Est. API Cost</div><div class="v">$${{(data.estimated_cost_usd||0).toFixed(2)}}</div></div>
        <div class="kpi" id="kpi-cache-saved"><div class="k">Cache Saved</div><div class="v" style="color:var(--ok)">$${{(data.cache_savings_usd||0).toFixed(2)}}</div></div>
      </div>
      ${{shieldHtml}}
      <div class="card" id="budget-card" style="margin-top:12px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:8px">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <strong style="font-size:13px">Spend Budget Guardrail</strong>
            <span id="budget-status-pill" class="tc-kind">ON TRACK</span>
          </div>
          <label style="font-size:12px;color:var(--muted);display:inline-flex;align-items:center;gap:6px">
            Target (USD):
            <input id="budget-limit-input" class="annot-input" type="number" min="0.01" step="0.5" style="width:88px" />
          </label>
        </div>
        <div class="bar-track" style="height:10px;border-radius:999px;overflow:hidden">
          <div id="budget-bar-fill" class="bar-fill" style="width:0%;height:100%;transition:width .2s"></div>
        </div>
        <div id="budget-summary-line" style="font-family:var(--mono);font-size:11.5px;color:var(--text-2);margin-top:6px"></div>
      </div>
    </div>
    <div class="card" id="projects-card" style="margin-bottom:14px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          <h3 style="margin:0">Project Portfolio (Click to Filter)</h3>
          <span class="tc-kind">${{(projectsList || []).length}} project(s)</span>
        </div>
        <div style="display:flex;gap:4px;flex-wrap:wrap">
          ${{[['cost', 'Spend'], ['savings', 'Saved'], ['tokens', 'Tokens'], ['sessions', 'Sessions'], ['errors', 'Errors'], ['recent', 'Recent']].map(([val, lbl]) => `<button type="button" class="tab-btn ${{state.analyticsProjectSort===val?'active':''}}" data-proj-sort="${{val}}">${{lbl}}</button>`).join('')}}
        </div>
      </div>
      ${{(() => {{
        const pList = projectsList || [];
        if (!pList.length) return '<div style="font-size:12px;color:var(--muted)">No project telemetry indexed yet.</div>';
        const metricVal = p => {{
          const s = state.analyticsProjectSort || 'cost';
          if (s === 'tokens') return Number(p.total_tokens || 0);
          if (s === 'sessions') return Number(p.sessions || 0);
          if (s === 'errors') return Number(p.errors || 0);
          if (s === 'savings') return Number(p.cache_savings_usd || 0);
          return Number(p.estimated_cost_usd || 0);
        }};
        const maxM = Math.max(0.0001, ...pList.map(metricVal));
        return pList.map(p => {{
          const pct = state.analyticsProjectSort === 'recent' ? 100 : Math.max(3, (metricVal(p) / maxM) * 100);
          const agDots = (p.agents || []).slice(0, 4).map(ag => `<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${{agentColor(ag)}}" title="${{esc(ag)}}"></span>`).join('');
          const cachePct = Math.round((p.cache_hit_ratio || 0) * 100);
          const errTag = (p.errors || 0) > 0 ? `<span style="color:var(--warn)">${{p.errors}} err</span>` : `<span style="color:var(--ok)">0 err</span>`;
          const savTag = (p.cache_savings_usd || 0) >= 0.005 ? `<span style="color:var(--ok)">saved $${{Number(p.cache_savings_usd).toFixed(2)}}</span>` : '';
          return `
            <div class="proj-row" data-filter-proj="${{esc(p.project)}}" title="Click to filter sidebar to ${{esc(p.project)}}">
              <div style="min-width:0">
                <div style="display:flex;align-items:center;gap:6px;min-width:0">
                  <strong style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${{esc(p.project)}}</strong>
                  <span style="display:inline-flex;gap:3px;flex-shrink:0">${{agDots}}</span>
                </div>
                <div style="font-family:var(--mono);font-size:10.5px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${{esc(p.top_model || (p.agents || []).join(', '))}} · ${{(p.last_active || '').slice(0, 10) || 'n/a'}}</div>
              </div>
              <div class="bar-track"><div class="bar-fill" style="width:${{pct.toFixed(1)}}%;background:${{state.analyticsProjectSort==='savings'?'var(--ok)':state.analyticsProjectSort==='errors'?'var(--warn)':'var(--accent)'}}"></div></div>
              <div class="proj-meta">
                <span>${{p.sessions}} sess</span>
                <span>${{fmtTok(p.total_tokens || 0)}}</span>
                <span>${{cachePct}}% cache</span>
                <strong>$${{Number(p.estimated_cost_usd || 0).toFixed(2)}}</strong>
                ${{savTag}}
                ${{errTag}}
                <button type="button" class="btn" style="padding:2px 7px;font-size:11px" data-proj-distill="${{esc(p.project)}}" title="Distill AGENTS.md for ${{esc(p.project)}}">Distill</button>
              </div>
            </div>`;
        }}).join('');
      }})()}}
    </div>
    ${{renderActivityHeatmap(data.heatmap_days || data.by_day || [], data.active_days || (data.by_day || []).length, data.longest_streak_days || 0)}}
    ${{renderDailyTrend(data.by_day || [])}}
    <div class="analytics-grid">
      <div class="card">
        <h3>By Agent (Click to Filter)</h3>
        ${{(data.by_agent||[]).map(a => `
          <div class="bar-row clickable" data-filter-agent="${{esc(a.agent)}}" title="Click to filter sidebar to ${{esc(a.agent)}} sessions">
            <span><strong style="color:${{agentColor(a.agent)}}">${{esc(a.agent)}}</strong></span>
            <div class="bar-track"><div class="bar-fill" style="width:${{(a.sessions/maxAg*100).toFixed(1)}}%;background:${{agentColor(a.agent)}}"></div></div>
            <span class="bar-val">${{a.sessions}} · $${{a.estimated_cost_usd.toFixed(2)}}</span>
          </div>`).join('')}}
      </div>
      <div class="card">
        <h3>Top Projects (Click to Distill)</h3>
        ${{(data.by_project||[]).slice(0, 8).map(p => `
          <div class="bar-row clickable" data-distill-proj="${{esc(p.project)}}" title="Click to distill AGENTS.md for ${{esc(p.project)}}">
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${{esc(p.project)}}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${{(p.sessions/maxPr*100).toFixed(1)}}%;background:var(--accent)"></div></div>
            <span class="bar-val">${{p.sessions}} · ${{p.agents.length}}ag</span>
          </div>`).join('')}}
      </div>
      <div class="card">
        <h3>Most Edited Files (Click for Blame)</h3>
        ${{(data.top_edited_files||[]).slice(0, 8).map(f => `
          <div class="bar-row clickable" data-blame-file="${{esc(f.file)}}" title="Click to see why ${{esc(f.file)}} changed across agents">
            <span style="font-family:var(--mono);font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${{esc(f.file.split('/').slice(-2).join('/'))}}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${{(f.sessions/maxFile*100).toFixed(1)}}%;background:var(--ok)"></div></div>
            <span class="bar-val">${{f.sessions}} sess</span>
          </div>`).join('') || '<span style="color:var(--muted)">No edited file records yet.</span>'}}
      </div>
      <div class="card">
        <h3>Friction &amp; Cost Hotspots (Click to Inspect)</h3>
        ${{(waste||[]).slice(0, 6).map(w => `
          <div class="bar-row clickable" data-jump-sess="${{esc(w.id)}}" title="${{esc(w.top_finding)}}">
            <span style="font-family:var(--mono);font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><strong style="color:${{w.grade==='A'?'var(--ok)':w.grade==='B'?'var(--accent)':'var(--warn)'}}">[${{esc(w.grade)}}]</strong> ${{esc(w.title.slice(0, 32))}}</span>
            <span style="font-size:11px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${{esc(w.top_finding)}}</span>
            <span class="bar-val">$${{(w.estimated_cost_usd||0).toFixed(2)}}</span>
          </div>`).join('') || '<span style="color:var(--muted)">No hotspots detected.</span>'}}
      </div>
    </div>
    <div class="card" id="models-card" style="margin-top:16px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <h3 style="margin:0">Spend &amp; Tokens by Model</h3>
        <span class="tc-kind" style="color:var(--ok)">${{modelsList.length}} model(s) · saved $${{(data.cache_savings_usd||0).toFixed(2)}} via prompt cache</span>
      </div>
      ${{modelsList.length ? modelsList.slice(0, 8).map(m => {{
        const costVal = Number(m.estimated_cost_usd || 0);
        const savedVal = Number(m.cache_savings_usd || 0);
        const pct = costVal > 0 ? (costVal / maxModelCost) * 100 : ((m.total_tokens || 0) / maxModelTok) * 100;
        const savedTag = savedVal >= 0.005 ? ` · <span style="color:var(--ok)">saved $${{savedVal.toFixed(2)}}</span>` : '';
        return `
          <div class="model-row clickable" data-filter-model="${{esc(m.model)}}" title="Click to inspect latest ${{esc(m.model)}} session">
            <span style="font-family:var(--mono);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${{esc(m.model)}}"><strong>${{esc(m.model)}}</strong></span>
            <div class="bar-track"><div class="bar-fill" style="width:${{Math.max(2, pct).toFixed(1)}}%;background:var(--accent)"></div></div>
            <span class="bar-val">${{m.sessions}} sess · ${{fmtTok(m.total_tokens || 0)}} · $${{costVal.toFixed(2)}}${{savedTag}}</span>
          </div>`;
      }}).join('') : '<div style="font-size:12px;color:var(--muted)">No model metadata indexed yet.</div>'}}
    </div>
    <div class="card" id="whatif-card" style="margin-top:16px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <h3 style="margin:0">What-If Model Cost Simulator (Same Tokens &amp; Cache Ratio)</h3>
        <span class="tc-kind">Actual: $${{Number((whatifRep && whatifRep.actual_cost_usd) || 0).toFixed(2)}} across ${{(whatifRep && whatifRep.session_count) || 0}} session(s)</span>
      </div>
      ${{(() => {{
        const scs = (whatifRep && whatifRep.scenarios) || [];
        if (!scs.length) return '<div style="font-size:12px;color:var(--muted)">No sessions in this time window to simulate.</div>';
        const maxSim = Math.max(0.0001, Number(whatifRep.actual_cost_usd || 0), ...scs.map(x => Number(x.simulated_cost_usd || 0)));
        return scs.map(sc => {{
          const sim = Number(sc.simulated_cost_usd || 0);
          const dUsd = Number(sc.delta_usd || 0);
          const dPct = Number(sc.delta_pct || 0);
          const pct = Math.max(2, (sim / maxSim) * 100);
          const isCheaper = dUsd < -0.0005;
          const isPricier = dUsd > 0.0005;
          const col = isCheaper ? 'var(--ok)' : (isPricier ? 'var(--warn)' : 'var(--muted)');
          const barCol = isCheaper ? 'var(--ok)' : (isPricier ? 'var(--warn)' : 'var(--accent)');
          const sign = dUsd > 0 ? '+' : '';
          const deltaStr = `${{sign}}${{dPct.toFixed(0)}}% (${{dUsd < 0 ? '-$' + Math.abs(dUsd).toFixed(2) : sign + '$' + dUsd.toFixed(2)}})`;
          return `
            <div class="model-row">
              <span style="font-family:var(--mono);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><strong>${{esc(sc.label)}}</strong></span>
              <div class="bar-track"><div class="bar-fill" style="width:${{pct.toFixed(1)}}%;background:${{barCol}}"></div></div>
              <span class="bar-val">$${{sim.toFixed(2)}} · <span style="color:${{col}}">${{deltaStr}}</span></span>
            </div>`;
        }}).join('');
      }})()}}
    </div>
    <div class="card" id="tools-card" style="margin-top:16px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <h3 style="margin:0">Tool &amp; MCP Server Reliability</h3>
        <span class="tc-kind">${{(toolsTel && toolsTel.total_calls) || 0}} calls · ${{(toolsTel && toolsTel.unique_tools) || 0}} tools · ${{Math.round(((toolsTel && toolsTel.error_rate) || 0) * 1000) / 10}}% fail rate</span>
      </div>
      ${{(() => {{
        const kinds = (toolsTel && toolsTel.by_kind) || [];
        const kindColors = {{ shell: '#f59e0b', read: '#3b82f6', write: '#10b981', search: '#8b5cf6', web: '#06b6d4', other: '#64748b' }};
        const segs = kinds.map(k => `<div style="width:${{Math.max(2, (k.share || 0) * 100).toFixed(1)}}%;height:100%;background:${{kindColors[k.kind] || '#64748b'}}" title="${{esc(k.kind)}}: ${{k.calls}} calls (${{Math.round((k.share||0)*100)}}%)"></div>`).join('');
        const leg = kinds.map(k => `<span style="display:inline-flex;align-items:center;gap:4px;font-family:var(--mono);font-size:11px;color:var(--text-2)"><span style="width:8px;height:8px;border-radius:2px;background:${{kindColors[k.kind] || '#64748b'}}"></span>${{esc(k.kind)}} ${{Math.round((k.share||0)*100)}}%</span>`).join('');
        const tList = (toolsTel && toolsTel.tools) || [];
        const maxTC = Math.max(1, ...tList.map(t => t.calls || 0));
        const rowsHtml = tList.slice(0, 8).map(t => {{
          const errPct = Math.round((t.error_rate || 0) * 1000) / 10;
          const eCol = t.errors === 0 ? 'var(--ok)' : (errPct >= 20 ? 'var(--err)' : 'var(--warn)');
          const jumpAttrs = t.last_error_session_id ? ` class="model-row clickable" data-jump-sess="${{esc(t.last_error_session_id)}}" data-jump-turn="${{t.last_error_turn_index ?? 0}}" title="Click to inspect latest failing ${{esc(t.name)}} turn"` : ' class="model-row"';
          return `
            <div${{jumpAttrs}}>
              <span style="font-family:var(--mono);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${{esc(t.name)}}"><strong>${{esc(t.name)}}</strong> <span style="color:var(--muted);font-size:10.5px">${{esc(t.kind)}}</span></span>
              <div class="bar-track"><div class="bar-fill" style="width:${{((t.calls || 0) / maxTC * 100).toFixed(1)}}%;background:${{kindColors[t.kind] || 'var(--accent)'}}"></div></div>
              <span class="bar-val">${{t.calls}} calls · <span style="color:${{eCol}}">${{t.errors}} err (${{errPct}}%)</span></span>
            </div>`;
        }}).join('');
        return kinds.length
          ? `<div style="display:flex;height:8px;border-radius:999px;overflow:hidden;background:var(--surface-2);margin-bottom:8px">${{segs}}</div>
             <div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:12px">${{leg}}</div>
             ${{rowsHtml}}`
          : '<div style="font-size:12px;color:var(--muted)">No tool calls indexed yet.</div>';
      }})()}}
    </div>
    <div class="card" id="audit-card" style="margin-top:16px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:8px">
        <h3 style="margin:0">Local Transcript Secret-Leak Audit (16 Credential Rules · Masked Only)</h3>
        <span class="tc-kind" style="color:${{(audit && audit.total_findings > 0) ? 'var(--warn)' : 'var(--ok)'}}">${{(audit && audit.total_findings > 0) ? `${{audit.total_findings}} finding(s) in ${{audit.sessions_with_secrets}} session(s)` : 'Clean · 0 findings'}}</span>
      </div>
      ${{(audit && audit.findings && audit.findings.length) ? audit.findings.slice(0, 8).map(f => `
        <div class="bar-row clickable" data-jump-sess="${{esc(f.session_id)}}" data-jump-turn="${{f.turn_index}}" title="Click to inspect redacted turn #${{f.turn_index + 1}}">
          <span style="font-family:var(--mono);font-size:11px"><strong style="color:var(--warn)">${{esc(f.kind)}}</strong> · ${{esc(f.agent)}}</span>
          <span style="font-family:var(--mono);font-size:11px;color:var(--text-2);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${{esc(f.masked)}} · ${{esc(f.project)}} (#${{f.turn_index + 1}})</span>
          <span class="bar-val">Inspect →</span>
        </div>`).join('') : '<div style="font-size:12px;color:var(--muted)">No plaintext API keys or tokens detected across indexed sessions.</div>'}}
    </div>
    <div class="card" style="margin-top:16px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <h3 style="margin:0">Shareable AI Coding Footprint Card (SVG)</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn" id="btn-card-theme">Switch Card Theme</button>
          <button class="btn primary" id="btn-card-dl">Download SVG</button>
        </div>
      </div>
      <div id="card-preview" style="border-radius:10px;overflow:hidden;border:1px solid var(--border);background:var(--bg)"></div>
    </div>
    <div class="card" style="margin-top:16px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <h3 style="margin:0">Engineering Standup Digest (Last 7 Days)</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn" id="btn-digest-fmt">Format: Markdown</button>
          <button class="btn primary" id="btn-digest-copy">Copy Digest</button>
        </div>
      </div>
      <pre id="digest-preview" style="margin:0;padding:12px;border-radius:8px;border:1px solid var(--border);background:var(--bg);font-family:var(--mono);font-size:12px;line-height:1.5;white-space:pre-wrap;max-height:280px;overflow:auto">Loading digest…</pre>
    </div>`;

  pane.querySelectorAll('[data-an-since]').forEach(btn => btn.addEventListener('click', () => {{
    state.analyticsSince = btn.dataset.anSince;
    renderAnalytics();
  }}));
  pane.querySelectorAll('[data-proj-sort]').forEach(btn => btn.addEventListener('click', () => {{
    state.analyticsProjectSort = btn.dataset.projSort;
    renderAnalytics();
  }}));
  pane.querySelectorAll('[data-proj-distill]').forEach(btn => btn.addEventListener('click', ev => {{
    ev.stopPropagation();
    openDistillModal(btn.dataset.projDistill);
  }}));
  pane.querySelectorAll('[data-filter-proj]').forEach(row => row.addEventListener('click', async () => {{
    const proj = row.dataset.filterProj;
    state.projectFilter = proj;
    const sel = document.getElementById('project-select');
    if (sel) sel.value = proj;
    await refreshList();
    const target = state.sessions.find(s => (s.project || '(unknown)') === proj);
    if (target) await selectSession(target.id);
  }}));
  const csvBtn = document.getElementById('btn-export-csv');
  if (csvBtn) csvBtn.addEventListener('click', downloadAnalyticsCsv);
  const repBtn = document.getElementById('btn-export-report');
  if (repBtn) repBtn.addEventListener('click', downloadAnalyticsReport);
  pane.querySelectorAll('[data-hm-day]').forEach(el => el.addEventListener('click', async () => {{
    const day = el.dataset.hmDay;
    const match = state.sessions.find(s => String(s.updated_at || '').startsWith(day));
    if (match) await selectSession(match.id);
  }}));
  pane.querySelectorAll('[data-filter-agent]').forEach(el => el.addEventListener('click', async () => {{
    const ag = el.dataset.filterAgent;
    state.agentFilter = ag;
    await refreshList();
    const target = state.sessions.find(s => s.agent === ag);
    if (target) await selectSession(target.id);
  }}));
  pane.querySelectorAll('[data-filter-model]').forEach(el => el.addEventListener('click', async () => {{
    const mdl = el.dataset.filterModel;
    const target = state.sessions.find(s => s.model === mdl);
    if (target) {{
      await selectSession(target.id);
    }} else {{
      const inp = document.getElementById('global-search');
      if (inp) {{ inp.value = mdl; state.query = mdl; await refreshList(); }}
    }}
  }}));

  const BUDGET_KEY = 'session-loom-budget-usd-v1';
  const spentUsd = Number(data.estimated_cost_usd || 0);
  const budgetInp = document.getElementById('budget-limit-input');
  const defaultBudget = DEMO ? 1.0 : 25.0;
  let storedBudget = defaultBudget;
  try {{
    const rawB = Number(localStorage.getItem(BUDGET_KEY));
    if (Number.isFinite(rawB) && rawB > 0) storedBudget = rawB;
  }} catch (_) {{}}
  budgetInp.value = String(storedBudget);
  function updateBudgetGauge() {{
    const limit = Math.max(0.01, Number(budgetInp.value) || defaultBudget);
    try {{ localStorage.setItem(BUDGET_KEY, String(limit)); }} catch (_) {{}}
    const ratio = spentUsd / limit;
    const pct = Math.round(ratio * 1000) / 10;
    const status = spentUsd > limit ? 'OVER BUDGET' : (ratio >= 0.8 ? 'NEAR LIMIT' : 'ON TRACK');
    const col = spentUsd > limit ? 'var(--err)' : (ratio >= 0.8 ? 'var(--warn)' : 'var(--ok)');
    const fill = document.getElementById('budget-bar-fill');
    const pill = document.getElementById('budget-status-pill');
    const line = document.getElementById('budget-summary-line');
    if (fill) {{ fill.style.width = `${{Math.min(100, pct).toFixed(1)}}%`; fill.style.background = col; }}
    if (pill) {{ pill.textContent = status; pill.style.color = col; pill.style.borderColor = col; }}
    if (line) {{
      const rem = limit - spentUsd;
      line.textContent = rem >= 0
        ? `$${{spentUsd.toFixed(3)}} / $${{limit.toFixed(2)}} used (${{pct.toFixed(1)}}%) · $${{rem.toFixed(3)}} remaining in current window`
        : `$${{spentUsd.toFixed(3)}} / $${{limit.toFixed(2)}} used (${{pct.toFixed(1)}}%) · exceeded by $${{Math.abs(rem).toFixed(3)}}`;
    }}
  }}
  updateBudgetGauge();
  budgetInp.addEventListener('input', updateBudgetGauge);

  let digestFmt = 'markdown';
  async function renderDigestPreview() {{
    const el = document.getElementById('digest-preview');
    if (!el) return;
    const res = await apiGet(`/api/digest?days=7&format=${{digestFmt}}`);
    el.textContent = res.formatted || '';
  }}
  renderDigestPreview();
  document.getElementById('btn-digest-fmt').addEventListener('click', e => {{
    digestFmt = digestFmt === 'markdown' ? 'slack' : 'markdown';
    e.target.textContent = digestFmt === 'markdown' ? 'Format: Markdown' : 'Format: Slack';
    renderDigestPreview();
  }});
  document.getElementById('btn-digest-copy').addEventListener('click', e => {{
    const txt = document.getElementById('digest-preview')?.textContent || '';
    if (!txt || !navigator.clipboard) return;
    navigator.clipboard.writeText(txt).then(() => {{
      const old = e.target.textContent;
      e.target.textContent = 'Copied!';
      setTimeout(() => e.target.textContent = old, 1200);
    }});
  }});

  let cardTheme = document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
  async function renderCardPreview() {{
    const box = document.getElementById('card-preview');
    if (!box) return;
    let svgText = '';
    if (DEMO && DEMO.card_svg) {{
      svgText = DEMO.card_svg[cardTheme] || DEMO.card_svg.dark || '';
    }} else {{
      svgText = await fetch(`/api/card.svg?theme=${{cardTheme}}`).then(r => r.text());
    }}
    box.innerHTML = svgText.replace('<svg ', '<svg style="display:block;width:100%;height:auto" ');
    box.dataset.svg = svgText;
  }}
  renderCardPreview();
  document.getElementById('btn-card-theme').addEventListener('click', () => {{
    cardTheme = cardTheme === 'dark' ? 'light' : 'dark';
    renderCardPreview();
  }});
  document.getElementById('btn-card-dl').addEventListener('click', () => {{
    const svgText = document.getElementById('card-preview')?.dataset.svg || '';
    if (!svgText) return;
    const blob = new Blob([svgText], {{ type: 'image/svg+xml' }});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `ai-coding-footprint-${{cardTheme}}.svg`;
    a.click();
  }});

  pane.querySelectorAll('[data-distill-proj]').forEach(el => el.addEventListener('click', () => {{
    openDistillModal(el.dataset.distillProj);
  }}));
  pane.querySelectorAll('[data-blame-file]').forEach(el => el.addEventListener('click', () => {{
    openBlameModal(el.dataset.blameFile);
  }}));
  pane.querySelectorAll('[data-jump-sess]').forEach(el => el.addEventListener('click', () => {{
    const turnIdx = el.dataset.jumpTurn !== undefined ? Number(el.dataset.jumpTurn) : null;
    selectSession(el.dataset.jumpSess, turnIdx);
  }}));
  const archBtn = document.getElementById('btn-archive-now');
  if (archBtn) {{
    archBtn.addEventListener('click', async () => {{
      archBtn.disabled = true;
      archBtn.textContent = 'Archiving…';
      const r = await fetch('/api/archive', {{ method: 'POST' }}).then(x => x.json());
      archBtn.textContent = `Vault Saved (+${{r.archived_new}} new)`;
      archBtn.disabled = false;
    }});
  }}
}}

function setUrlHash(nextHash) {{
  try {{
    if (window.location.hash !== nextHash) {{
      history.replaceState(null, '', nextHash);
    }}
  }} catch (_) {{}}
}}

async function applyHashRoute() {{
  const raw = (window.location.hash || '').replace(/^#/, '');
  if (!raw) return false;
  if (raw === 'analytics') {{
    await renderAnalytics();
    return true;
  }}
  if (raw === 'prompts') {{
    if (state.sessions.length && !state.selectedId) await selectSession(state.sessions[0].id);
    await openPromptsModal();
    return true;
  }}
  if (raw === 'commands') {{
    if (state.sessions.length && !state.selectedId) await selectSession(state.sessions[0].id);
    await openCommandsModal();
    return true;
  }}
  const params = new URLSearchParams(raw);
  const sid = params.get('session');
  if (sid && state.sessions.some(s => s.id === sid)) {{
    const tRaw = params.get('turn');
    const tIdx = tRaw !== null && /^\\d+$/.test(tRaw) ? Number(tRaw) : null;
    await selectSession(sid, tIdx);
    return true;
  }}
  return false;
}}

async function selectSession(id, highlightTurn = null) {{
  state.view = 'session';
  document.getElementById('btn-stats').classList.remove('active');
  state.selectedId = id;
  state.highlightTurn = highlightTurn;
  state.turnFilter = 'all';
  state.turnQuery = '';
  const hParams = new URLSearchParams({{ session: id }});
  if (highlightTurn !== null && Number.isFinite(highlightTurn)) hParams.set('turn', String(highlightTurn));
  setUrlHash('#' + hParams.toString());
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

async function openDistillModal(preferredProject = null) {{
  const projects = Array.from(new Set(state.sessions.map(s => s.project).filter(Boolean)));
  const sel = document.getElementById('distill-proj');
  sel.innerHTML = projects.map(p => `<option value="${{esc(p)}}">${{esc(p)}}</option>`).join('');
  if (preferredProject && projects.includes(preferredProject)) sel.value = preferredProject;
  else if (state.selectedSession && projects.includes(state.selectedSession.project)) sel.value = state.selectedSession.project;
  document.getElementById('distill-modal').classList.add('open');
  await refreshDistill();
}}

async function refreshDistill() {{
  const proj = document.getElementById('distill-proj').value;
  if (!proj) return;
  const res = await apiGet('/api/distill?project=' + encodeURIComponent(proj));
  document.getElementById('distill-text').textContent = res.content || '';
}}

async function openBlameModal(filePath) {{
  document.getElementById('blame-title').textContent = 'Cross-Agent Blame — ' + filePath;
  document.getElementById('blame-modal').classList.add('open');
  const body = document.getElementById('blame-body');
  body.innerHTML = '<div class="empty" style="padding:24px">Tracing sessions…</div>';
  const res = await apiGet('/api/blame?file=' + encodeURIComponent(filePath));
  if (!res.matches || !res.matches.length) {{
    body.innerHTML = '<div class="empty" style="padding:24px">No sessions found touching this file.</div>';
    return;
  }}
  body.innerHTML = res.matches.map(m => `
    <div class="blame-card">
      <div class="blame-card-head">
        <span class="agent-tag" style="background:${{agentColor(m.agent)}}">${{esc(m.agent)}}</span>
        <span class="tc-kind">${{esc(m.action)}}</span>
        <strong style="flex:1">${{esc(m.title)}}</strong>
        <span class="s-time">${{fmtDate(m.updated_at)}}</span>
        <button class="btn" data-jump="${{esc(m.session_id)}}">Open Session</button>
      </div>
      ${{m.why_prompt ? `<div class="blame-why"><strong>Why:</strong> ${{esc(m.why_prompt)}}</div>` : ''}}
      ${{m.outcome ? `<div class="blame-out"><strong>Outcome:</strong> ${{esc(m.outcome)}}</div>` : ''}}
    </div>`).join('');
  body.querySelectorAll('[data-jump]').forEach(btn => btn.addEventListener('click', () => {{
    document.getElementById('blame-modal').classList.remove('open');
    selectSession(btn.dataset.jump);
  }}));
}}

function copyResumeCommand() {{
  const s = state.selectedSession;
  if (!s) return;
  const raw = s.id.includes(':') ? s.id.split(':').slice(1).join(':') : s.id;
  let cmd = `session-loom resume "${{s.id}}"`;
  if (s.agent === 'claude') cmd = `claude --resume "${{raw}}"`;
  else if (s.agent === 'codex') cmd = `codex resume "${{raw}}"`;
  const btn = document.getElementById('btn-copy-resume');
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    navigator.clipboard.writeText(cmd).then(() => {{
      if (btn) {{ const old = btn.textContent; btn.textContent = 'Copied!'; setTimeout(() => btn.textContent = old, 1200); }}
    }}).catch(() => window.prompt('Resume / Teleport command:', cmd));
  }} else {{
    window.prompt('Resume / Teleport command:', cmd);
  }}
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

function downloadMarkdown() {{
  if (!state.selectedId) return;
  if (DEMO) {{
    const s = state.selectedSession;
    const md = `# ${{s.title}}\\n\\n- Agent: ${{s.agent}}\\n- Project: ${{s.project}}\\n\\n` + (s.turns||[]).map(t => `### #${{t.index+1}} ${{t.role}}\\n\\n${{t.text||''}}`).join('\\n\\n');
    const blob = new Blob([md], {{ type: 'text/markdown' }});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = state.selectedId.replace(/[:/]/g, '_') + '.md';
    a.click();
    return;
  }}
  window.location.href = `/api/sessions/${{encodeURIComponent(state.selectedId)}}/export?format=markdown`;
}}

function downloadJson() {{
  if (!state.selectedId) return;
  if (DEMO) {{
    const payload = {{ schema: 'session-loom/v1', session: state.selectedSession }};
    const blob = new Blob([JSON.stringify(payload, null, 2)], {{ type: 'application/json' }});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = state.selectedId.replace(/[:/]/g, '_') + '.json';
    a.click();
    return;
  }}
  window.location.href = `/api/sessions/${{encodeURIComponent(state.selectedId)}}/export?format=json`;
}}

async function openCompareModal() {{
  if (state.sessions.length < 2) return;
  const opts = state.sessions.slice(0, 60).map(s => `<option value="${{esc(s.id)}}">[${{esc(s.agent)}}] ${{esc(s.title.slice(0, 46))}}</option>`).join('');
  const selL = document.getElementById('cmp-left');
  const selR = document.getElementById('cmp-right');
  selL.innerHTML = opts;
  selR.innerHTML = opts;
  const claudeS = state.sessions.find(s => s.agent === 'claude');
  const codexS = state.sessions.find(s => s.agent === 'codex');
  selL.value = (state.selectedId && state.selectedId !== state.sessions[1]?.id) ? state.selectedId : (claudeS?.id || state.sessions[0].id);
  selR.value = (selL.value === claudeS?.id && codexS) ? codexS.id : (state.sessions.find(s => s.id !== selL.value)?.id || state.sessions[1].id);
  document.getElementById('compare-modal').classList.add('open');
  await refreshCompare();
}}

async function refreshCompare() {{
  const l = document.getElementById('cmp-left').value;
  const r = document.getElementById('cmp-right').value;
  const body = document.getElementById('compare-body');
  if (!l || !r) return;
  const d = await apiGet(`/api/compare?left=${{encodeURIComponent(l)}}&right=${{encodeURIComponent(r)}}`);
  const sgn = (n, fmt = x => String(x)) => (n > 0 ? '+' : (n < 0 ? '-' : '')) + fmt(Math.abs(n || 0));
  const rows = [
    ['Agent', d.left.agent, d.right.agent, '—'],
    ['Model', d.left.model || 'n/a', d.right.model || 'n/a', '—'],
    ['Turns', d.left.turn_count, d.right.turn_count, sgn(d.delta.turns)],
    ['Tool Calls', d.left.tool_call_count, d.right.tool_call_count, sgn(d.delta.tool_calls)],
    ['Errors', d.left.error_count, d.right.error_count, sgn(d.delta.errors)],
    ['Total Tokens', fmtTok(d.left.total_tokens), fmtTok(d.right.total_tokens), sgn(d.delta.total_tokens, fmtTok)],
    ['Cache Hit', Math.round((d.left.cache_hit_ratio||0)*100)+'%', Math.round((d.right.cache_hit_ratio||0)*100)+'%', sgn(Math.round((d.delta.cache_hit_ratio||0)*100))+'%'],
    ['Est. Cost', '$'+(d.left.estimated_cost_usd||0).toFixed(4), '$'+(d.right.estimated_cost_usd||0).toFixed(4), sgn(d.delta.estimated_cost_usd, x => '$'+Math.abs(x).toFixed(4))],
    ['Efficiency', `${{d.left.efficiency_grade}} (${{d.left.efficiency_score}})`, `${{d.right.efficiency_grade}} (${{d.right.efficiency_score}})`, sgn(d.delta.efficiency_score)],
  ];
  body.innerHTML = `
    <table style="width:100%;border-collapse:collapse;font-family:var(--mono);font-size:12px">
      <thead><tr style="border-bottom:1px solid var(--border);color:var(--muted);text-align:left">
        <th style="padding:7px 8px">Metric</th><th style="padding:7px 8px">Left</th><th style="padding:7px 8px">Right</th><th style="padding:7px 8px">Delta</th>
      </tr></thead>
      <tbody>${{rows.map(rw => `<tr style="border-bottom:1px solid var(--border)"><td style="padding:7px 8px;color:var(--muted)">${{rw[0]}}</td><td style="padding:7px 8px">${{esc(rw[1])}}</td><td style="padding:7px 8px">${{esc(rw[2])}}</td><td style="padding:7px 8px;font-weight:700">${{esc(rw[3])}}</td></tr>`).join('')}}</tbody>
    </table>
    <div style="margin-top:14px;display:grid;gap:8px;font-size:12px">
      <div><strong>Shared Edited Files (${{d.files.shared_edited.length}}):</strong> ${{d.files.shared_edited.map(f => `<span class="file-pill edited">${{esc(f)}}</span>`).join(' ') || '<span style="color:var(--muted)">None</span>'}}</div>
      <div><strong>Only Left (${{d.files.only_left_edited.length}}):</strong> ${{d.files.only_left_edited.map(f => `<span class="file-pill">${{esc(f)}}</span>`).join(' ') || '<span style="color:var(--muted)">None</span>'}}</div>
      <div><strong>Only Right (${{d.files.only_right_edited.length}}):</strong> ${{d.files.only_right_edited.map(f => `<span class="file-pill">${{esc(f)}}</span>`).join(' ') || '<span style="color:var(--muted)">None</span>'}}</div>
    </div>`;
}}

async function toggleTagFilter(tag) {{
  state.tagFilter = state.tagFilter === tag ? '' : (tag || '');
  const btn = document.getElementById('btn-tag-filter');
  if (btn) {{
    if (state.tagFilter) {{
      btn.textContent = `#${{state.tagFilter}} ×`;
      btn.style.display = 'inline-block';
    }} else {{
      btn.textContent = '';
      btn.style.display = 'none';
    }}
  }}
  await fetchSessions();
  await refreshList();
}}

async function fetchSessions() {{
  const params = new URLSearchParams({{ limit: '200', sort: state.sortBy }});
  if (state.sinceFilter) params.set('since', state.sinceFilter);
  if (state.errorsOnly) params.set('has_errors', '1');
  if (state.pinnedOnly) params.set('pinned', '1');
  if (state.tagFilter) params.set('tag', state.tagFilter);
  state.sessions = await apiGet('/api/sessions?' + params.toString());
}}

async function refreshList() {{
  const q = state.query.trim();
  const inp = document.getElementById('global-search');
  if (inp) inp.classList.remove('regex-err');
  if (q) {{
    const params = new URLSearchParams({{ q }});
    if (state.agentFilter) params.set('agent', state.agentFilter);
    if (state.projectFilter) params.set('project', state.projectFilter);
    if (state.sinceFilter) params.set('since', state.sinceFilter);
    if (state.regexSearch) params.set('regex', '1');
    try {{
      state.hits = await apiGet('/api/search?' + params.toString());
    }} catch (_) {{
      if (inp) inp.classList.add('regex-err');
      state.hits = [];
    }}
  }} else {{
    state.hits = null;
  }}
  renderProjectOptions();
  renderChips();
  renderList();
}}

async function boot() {{
  hydrateDemoAnnotations();
  await fetchSessions();
  renderProjectOptions();
  renderChips();
  renderList();
  const routed = await applyHashRoute();
  if (!routed && state.sessions.length) {{
    await selectSession(state.sessions[0].id);
  }}
}}
window.addEventListener('hashchange', () => {{ applyHashRoute(); }});
document.addEventListener('click', () => {{
  const m = document.getElementById('export-menu');
  const b = document.getElementById('btn-export-menu');
  if (m && m.classList.contains('open')) {{
    m.classList.remove('open');
    if (b) b.setAttribute('aria-expanded', 'false');
  }}
}});

let searchTimer = null;
document.getElementById('global-search').addEventListener('input', e => {{
  state.query = e.target.value;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(refreshList, 140);
}});
document.getElementById('btn-regex-search').addEventListener('click', e => {{
  state.regexSearch = !state.regexSearch;
  e.target.classList.toggle('active', state.regexSearch);
  if (state.query.trim()) refreshList();
}});
document.getElementById('btn-stats').addEventListener('click', renderAnalytics);
document.getElementById('btn-pinned-only').addEventListener('click', async e => {{
  state.pinnedOnly = !state.pinnedOnly;
  e.target.classList.toggle('pin-active', state.pinnedOnly);
  await fetchSessions();
  await refreshList();
}});
document.getElementById('btn-tag-filter').addEventListener('click', async () => {{
  await toggleTagFilter('');
}});
document.getElementById('btn-errors-only').addEventListener('click', async e => {{
  state.errorsOnly = !state.errorsOnly;
  e.target.classList.toggle('err-active', state.errorsOnly);
  await fetchSessions();
  await refreshList();
}});
document.getElementById('project-select').addEventListener('change', async e => {{
  state.projectFilter = e.target.value;
  await refreshList();
}});
document.getElementById('since-select').addEventListener('change', async e => {{
  state.sinceFilter = e.target.value;
  await fetchSessions();
  await refreshList();
}});
document.getElementById('sort-select').addEventListener('change', async e => {{
  state.sortBy = e.target.value;
  await fetchSessions();
  renderList();
}});
document.getElementById('btn-distill').addEventListener('click', () => openDistillModal());
document.getElementById('btn-compare').addEventListener('click', openCompareModal);
document.getElementById('cmp-left').addEventListener('change', refreshCompare);
document.getElementById('cmp-right').addEventListener('change', refreshCompare);
let liveTimer = null;
document.getElementById('btn-live').addEventListener('click', e => {{
  if (DEMO) return;
  if (liveTimer) {{
    clearInterval(liveTimer);
    liveTimer = null;
    e.target.classList.remove('shield-ok');
    e.target.textContent = 'Live';
  }} else {{
    e.target.classList.add('shield-ok');
    e.target.textContent = '● Live';
    liveTimer = setInterval(async () => {{
      const rep = await fetch('/api/sync', {{ method: 'POST' }}).then(x => x.json());
      if (rep.indexed_sessions > 0) {{
        await fetchSessions();
        await refreshList();
      }}
    }}, 5000);
  }}
}});
document.getElementById('brand-home').addEventListener('click', () => {{
  if (state.selectedId) selectSession(state.selectedId);
}});
document.getElementById('btn-theme').addEventListener('click', () => {{
  const cur = document.documentElement.getAttribute('data-theme');
  document.documentElement.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
}});
document.getElementById('btn-sync').addEventListener('click', async e => {{
  if (DEMO) return;
  e.target.disabled = true;
  e.target.textContent = 'Syncing…';
  await fetch('/api/sync', {{ method: 'POST' }});
  await fetchSessions();
  await refreshList();
  e.target.textContent = 'Synced ✓';
  e.target.disabled = false;
  setTimeout(() => e.target.textContent = 'Sync', 1400);
}});

document.querySelectorAll('[data-close]').forEach(btn => btn.addEventListener('click', () => {{
  document.getElementById(btn.dataset.close).classList.remove('open');
}}));
document.querySelectorAll('.modal-backdrop').forEach(bd => bd.addEventListener('click', e => {{
  if (e.target === bd) bd.classList.remove('open');
}}));

document.getElementById('ho-fmt').addEventListener('change', refreshHandoff);
document.getElementById('ho-budget').addEventListener('input', refreshHandoff);
document.getElementById('distill-proj').addEventListener('change', refreshDistill);

document.getElementById('btn-copy-handoff').addEventListener('click', async e => {{
  await navigator.clipboard.writeText(document.getElementById('handoff-text').textContent);
  e.target.textContent = 'Copied ✓';
  setTimeout(() => e.target.textContent = 'Copy Brief', 1600);
}});
document.getElementById('btn-copy-distill').addEventListener('click', async e => {{
  await navigator.clipboard.writeText(document.getElementById('distill-text').textContent);
  e.target.textContent = 'Copied ✓';
  setTimeout(() => e.target.textContent = 'Copy AGENTS.md', 1600);
}});

// Client-side local session parser (100% in-browser, 0 bytes uploaded)
function redactClient(text) {{
  if (!text) return '';
  return String(text)
    .replace(/sk-ant-[A-Za-z0-9_-]{{16,}}/g, '[REDACTED:ANTHROPIC_KEY]')
    .replace(/sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{{20,}}/g, '[REDACTED:OPENAI_KEY]')
    .replace(/(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{{20,}}|github_pat_[A-Za-z0-9_]{{20,}}/g, '[REDACTED:GITHUB_TOKEN]')
    .replace(/AKIA[0-9A-Z]{{16}}/g, '[REDACTED:AWS_ACCESS_KEY]')
    .replace(/xox[baprs]-[A-Za-z0-9-]{{10,}}/g, '[REDACTED:SLACK_TOKEN]')
    .replace(/Bearer\\s+[A-Za-z0-9._-]{{20,}}/gi, 'Bearer [REDACTED:BEARER_TOKEN]');
}}

function parseLocalSessionFile(filename, rawText) {{
  const trimmed = (rawText || '').trim();
  if (!trimmed) return null;
  let agent = 'claude', model = '', project = 'local-file', cwd = '', branch = '';
  const turns = [];
  const filesEdited = new Set(), filesRead = new Set();
  const totalUsage = {{ input_tokens: 0, output_tokens: 0, cache_read_tokens: 0, cache_write_tokens: 0, reasoning_tokens: 0 }};

  const pushTurn = (role, text, ts, tcs, usage, thinking, mdl) => {{
    const cleanText = redactClient(text || '').trim();
    const cleanThink = redactClient(thinking || '').trim();
    const cleanTcs = (tcs || []).map(tc => ({{
      name: String(tc.name || 'tool'),
      kind: String(tc.kind || 'other'),
      arguments_preview: redactClient(String(tc.arguments_preview || '')).slice(0, 240),
      output_preview: redactClient(String(tc.output_preview || '')).slice(0, 320),
      is_error: Boolean(tc.is_error),
    }}));
    if (!cleanText && !cleanTcs.length && !cleanThink) return;
    const u = usage || {{}};
    const tu = {{
      input_tokens: Number(u.input_tokens || 0),
      output_tokens: Number(u.output_tokens || 0),
      cache_read_tokens: Number(u.cache_read_tokens || 0),
      cache_write_tokens: Number(u.cache_write_tokens || 0),
      reasoning_tokens: Number(u.reasoning_tokens || 0),
    }};
    tu.total_tokens = tu.input_tokens + tu.output_tokens + tu.cache_read_tokens + tu.cache_write_tokens + tu.reasoning_tokens;
    for (const k of ['input_tokens','output_tokens','cache_read_tokens','cache_write_tokens','reasoning_tokens']) totalUsage[k] += tu[k];
    if (mdl && !model) model = mdl;
    turns.push({{ index: turns.length, role: role === 'user' ? 'user' : 'assistant', timestamp: ts || new Date().toISOString(), text: cleanText, thinking: cleanThink, model: mdl || model, usage: tu, tool_calls: cleanTcs }});
  }};

  const classifyTool = (name, inp) => {{
    const low = String(name || '').toLowerCase();
    const fp = inp && (inp.file_path || inp.filePath || inp.path || inp.target_file || inp.target_path || '');
    if (/(write|edit|patch|replace)/.test(low)) {{ if (fp) filesEdited.add(String(fp)); return 'write'; }}
    if (/(read|view|cat|open|get_file)/.test(low)) {{ if (fp) filesRead.add(String(fp)); return 'read'; }}
    if (/(bash|shell|exec|command|terminal)/.test(low)) return 'shell';
    return 'other';
  }};

  let parsedSingle = null;
  if (trimmed.startsWith('{{') || trimmed.startsWith('[')) {{
    try {{ parsedSingle = JSON.parse(trimmed); }} catch (_) {{ parsedSingle = null; }}
  }}

  if (Array.isArray(parsedSingle)) {{
    agent = 'cline';
    for (const m of parsedSingle) {{
      if (!m || typeof m !== 'object') continue;
      const role = m.role === 'user' ? 'user' : 'assistant';
      const txt = typeof m.content === 'string' ? m.content : Array.isArray(m.content) ? m.content.filter(c => c.type === 'text').map(c => c.text).join('\\n') : '';
      pushTurn(role, txt, m.ts || m.timestamp, [], null, '', '');
    }}
  }} else if (parsedSingle && typeof parsedSingle === 'object' && (Array.isArray(parsedSingle.messages) || Array.isArray(parsedSingle.history) || Array.isArray(parsedSingle.requests))) {{
    if (Array.isArray(parsedSingle.history)) {{
      agent = 'continue';
      project = String(parsedSingle.workspaceDirectory || '').split('/').filter(Boolean).pop() || project;
      for (const h of parsedSingle.history) {{
        const msg = h?.message || h;
        if (msg?.role) pushTurn(msg.role, typeof msg.content === 'string' ? msg.content : JSON.stringify(msg.content || ''), msg.timestamp, [], null, '', msg.model);
      }}
    }} else if (Array.isArray(parsedSingle.requests)) {{
      agent = 'copilot';
      for (const r of parsedSingle.requests) {{
        if (r?.message?.text) pushTurn('user', r.message.text, r.timestamp ? new Date(r.timestamp).toISOString() : '', [], null, '', r.modelId);
        const respTxt = (r?.response || []).map(x => x?.value || '').filter(Boolean).join('\\n');
        if (respTxt) pushTurn('assistant', respTxt, r.timestamp ? new Date(r.timestamp).toISOString() : '', [], null, '', r.modelId);
      }}
    }} else {{
      agent = 'gemini';
      for (const m of parsedSingle.messages) {{
        const role = m.type === 'user' || m.role === 'user' ? 'user' : 'assistant';
        const txt = typeof m.content === 'string' ? m.content : JSON.stringify(m.content || '');
        const u = m.tokens ? {{ input_tokens: m.tokens.input || 0, output_tokens: m.tokens.output || 0, cache_read_tokens: m.tokens.cached || 0 }} : null;
        pushTurn(role, txt, m.timestamp, [], u, '', m.model);
      }}
    }}
  }} else {{
    const lines = trimmed.split(/\\r?\\n/).filter(Boolean);
    const tcById = {{}};
    for (const ln of lines) {{
      let obj;
      try {{ obj = JSON.parse(ln); }} catch (_) {{ continue; }}
      if (!obj || typeof obj !== 'object') continue;
      if (obj.cwd && !cwd) {{ cwd = String(obj.cwd); project = cwd.split('/').filter(Boolean).pop() || project; }}
      if (obj.gitBranch && !branch) branch = String(obj.gitBranch);
      if (obj.type === 'session_meta' && obj.payload) {{
        agent = 'codex';
        if (obj.payload.cwd) {{ cwd = String(obj.payload.cwd); project = cwd.split('/').filter(Boolean).pop() || project; }}
        continue;
      }}
      if (obj.type === 'response_item' && obj.payload) {{
        agent = 'codex';
        const p = obj.payload;
        if (p.type === 'message') {{
          const txt = (p.content || []).map(c => c.text || c.input_text || c.output_text || '').filter(Boolean).join('\\n');
          pushTurn(p.role || 'assistant', txt, obj.timestamp, [], null, '', p.model);
        }} else if (p.type === 'function_call') {{
          let args = {{}};
          try {{ args = JSON.parse(p.arguments || '{{}}'); }} catch (_) {{}}
          const tc = {{ name: p.name || 'tool', kind: classifyTool(p.name, args), arguments_preview: String(p.arguments || '').slice(0, 220), output_preview: '', is_error: false }};
          if (p.call_id) tcById[p.call_id] = tc;
          pushTurn('assistant', '', obj.timestamp, [tc], null, '', '');
        }} else if (p.type === 'function_call_output' && p.call_id && tcById[p.call_id]) {{
          const out = String(p.output || '');
          tcById[p.call_id].output_preview = redactClient(out).slice(0, 320);
          if (/exit code [1-9]|traceback|error:|failed/i.test(out)) tcById[p.call_id].is_error = true;
        }}
        continue;
      }}
      if (obj.type === 'user.message' || obj.type === 'assistant.message') {{
        agent = 'copilot';
        pushTurn(obj.type.startsWith('user') ? 'user' : 'assistant', obj.data?.content || '', obj.timestamp, [], null, '', obj.data?.model);
        continue;
      }}
      const msg = obj.message || obj;
      const role = msg.role || (obj.type === 'user' || obj.type === 'assistant' ? obj.type : '');
      if (role !== 'user' && role !== 'assistant') continue;
      if (obj.agent) agent = String(obj.agent);
      const content = msg.content ?? obj.text ?? '';
      let texts = [], think = '', tcs = [];
      if (typeof content === 'string') {{
        texts.push(content);
      }} else if (Array.isArray(content)) {{
        for (const blk of content) {{
          if (!blk || typeof blk !== 'object') continue;
          if (blk.type === 'text' && blk.text) texts.push(blk.text);
          else if (blk.type === 'thinking' && blk.thinking) think += blk.thinking + '\\n';
          else if (blk.type === 'tool_use') {{
            const tc = {{ name: blk.name || 'tool', kind: classifyTool(blk.name, blk.input), arguments_preview: JSON.stringify(blk.input || {{}}).slice(0, 220), output_preview: '', is_error: false }};
            if (blk.id) tcById[blk.id] = tc;
            tcs.push(tc);
          }} else if (blk.type === 'tool_result' && blk.tool_use_id && tcById[blk.tool_use_id]) {{
            const out = typeof blk.content === 'string' ? blk.content : JSON.stringify(blk.content || '');
            tcById[blk.tool_use_id].output_preview = redactClient(out).slice(0, 320);
            if (blk.is_error || /traceback|error:|failed/i.test(out)) tcById[blk.tool_use_id].is_error = true;
          }}
        }}
      }}
      const u = msg.usage ? {{
        input_tokens: msg.usage.input_tokens || 0,
        output_tokens: msg.usage.output_tokens || 0,
        cache_read_tokens: msg.usage.cache_read_input_tokens || msg.usage.cache_read_tokens || 0,
        cache_write_tokens: msg.usage.cache_creation_input_tokens || msg.usage.cache_write_tokens || 0,
      }} : null;
      pushTurn(role, texts.join('\\n'), obj.timestamp, tcs, u, think, msg.model);
    }}
  }}

  if (!turns.length) return null;
  totalUsage.total_tokens = totalUsage.input_tokens + totalUsage.output_tokens + totalUsage.cache_read_tokens + totalUsage.cache_write_tokens + totalUsage.reasoning_tokens;
  const denom = totalUsage.input_tokens + totalUsage.cache_read_tokens + totalUsage.cache_write_tokens;
  totalUsage.cache_hit_ratio = denom ? totalUsage.cache_read_tokens / denom : 0;
  const mLow = (model || '').toLowerCase();
  const rateTable = [
    ['claude-opus', [15, 75, 1.5, 18.75]],
    ['claude-sonnet', [3, 15, 0.3, 3.75]],
    ['claude-haiku', [1, 5, 0.1, 1.25]],
    ['gpt-5-mini', [0.25, 2, 0.025, 0.25]],
    ['gpt-5', [1.25, 10, 0.125, 1.25]],
    ['codex', [1.5, 6, 0.375, 1.5]],
    ['gemini-3-flash', [0.3, 2.5, 0.075, 0.3]],
    ['gemini-2.5-flash', [0.3, 2.5, 0.075, 0.3]],
    ['gemini', [1.25, 10, 0.31, 1.25]],
    ['deepseek-r1', [0.55, 2.19, 0.14, 0.55]],
    ['deepseek', [0.27, 1.1, 0.07, 0.27]],
  ];
  const [ip, op, cp, wp] = (rateTable.find(([k]) => mLow.includes(k)) || ['', [2, 8, 0.25, 2.5]])[1];
  const cost = (totalUsage.input_tokens * ip + totalUsage.output_tokens * op + totalUsage.cache_read_tokens * cp + totalUsage.cache_write_tokens * wp) / 1e6;
  const cacheSavings = (totalUsage.cache_read_tokens * Math.max(0, ip - cp)) / 1e6;
  const toolCalls = turns.reduce((a, t) => a + (t.tool_calls || []).length, 0);
  const errCount = turns.reduce((a, t) => a + (t.tool_calls || []).filter(c => c.is_error).length, 0);
  const firstUser = turns.find(t => t.role === 'user' && t.text);
  const title = (firstUser ? firstUser.text.split(/\\r?\\n/).find(l => l.trim().length > 2) : filename) || filename;
  const cleanId = `${{agent}}:local-${{filename.replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 16)}}-${{Math.random().toString(36).slice(2, 6)}}`;
  const score = Math.max(25, 100 - errCount * 8 - (totalUsage.total_tokens > 500000 && totalUsage.cache_hit_ratio < 0.3 ? 15 : 0));
  const grade = score >= 85 ? 'A' : score >= 70 ? 'B' : score >= 50 ? 'C' : 'D';
  const findings = [];
  if (errCount > 0) findings.push({{ severity: errCount >= 3 ? 'high' : 'medium', title: `${{errCount}} tool error(s) detected`, detail: 'Filter turns by "Errors" below to inspect failing commands.' }});
  const updatedAt = turns[turns.length - 1].timestamp || new Date().toISOString();
  const sessionObj = {{
    id: cleanId, agent, title: title.trim().slice(0, 96), project, cwd: cwd ? '~/…/' + project : '', git_branch: branch,
    model: model || 'local-import', started_at: turns[0].timestamp || updatedAt, updated_at: updatedAt,
    turn_count: turns.length, tool_call_count: toolCalls, error_count: errCount,
    usage: totalUsage, estimated_cost_usd: Number(cost.toFixed(4)), cache_savings_usd: Number(cacheSavings.toFixed(4)),
    files_edited: [...filesEdited].slice(0, 20), files_read: [...filesRead].slice(0, 20),
    diagnostics: {{ grade, score, findings }}, turns,
  }};
  const hoMd = `# Cross-Agent Handoff Brief (100% Local In-Browser)\\n\\n- **Source**: ${{agent}} (\\`${{filename}}\\`)\\n- **Project**: ${{project}}\\n- **Turns**: ${{turns.length}} | **Tool Calls**: ${{toolCalls}} | **Errors**: ${{errCount}}\\n- **Edited Files**: ${{sessionObj.files_edited.join(', ') || 'None detected'}}\\n\\n## Original Goal\\n${{(firstUser?.text || title).slice(0, 600)}}\\n\\n## Latest Context\\n${{(turns[turns.length - 1]?.text || '').slice(0, 800)}}`;
  return {{ session: sessionObj, handoff: hoMd }};
}}

async function handleLocalFiles(fileList) {{
  if (!DEMO || !fileList || !fileList.length) return;
  let loaded = 0, lastId = null;
  for (const f of Array.from(fileList)) {{
    const txt = await f.text();
    const res = parseLocalSessionFile(f.name, txt);
    if (!res) continue;
    DEMO.sessions.unshift(res.session);
    DEMO.handoffs = DEMO.handoffs || {{}};
    DEMO.handoffs[res.session.id] = {{ markdown: res.handoff, xml: `<handoff>\\n${{res.handoff}}\\n</handoff>`, json: JSON.stringify(res.session, null, 2) }};
    DEMO._dirty = true;
    lastId = res.session.id;
    loaded += 1;
  }}
  const st = document.getElementById('local-status');
  if (loaded > 0 && lastId) {{
    st.textContent = `✓ Loaded ${{loaded}} local session(s) in-browser (0 bytes uploaded)`;
    st.style.display = 'inline';
    await fetchSessions();
    await refreshList();
    await selectSession(lastId);
  }} else {{
    st.textContent = 'Could not parse session turns from that file (try a Claude/Codex/Gemini/Continue .jsonl or .json)';
    st.style.color = 'var(--warn)';
    st.style.display = 'inline';
  }}
}}

if (DEMO) {{
  const fileInp = document.getElementById('local-file-input');
  document.getElementById('btn-open-local').addEventListener('click', () => fileInp.click());
  fileInp.addEventListener('change', e => {{ handleLocalFiles(e.target.files); fileInp.value = ''; }});
  const overlay = document.getElementById('drop-overlay');
  let dragDepth = 0;
  window.addEventListener('dragenter', e => {{ e.preventDefault(); dragDepth += 1; overlay.classList.add('visible'); }});
  window.addEventListener('dragover', e => {{ e.preventDefault(); }});
  window.addEventListener('dragleave', () => {{ dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) overlay.classList.remove('visible'); }});
  window.addEventListener('drop', e => {{
    e.preventDefault(); dragDepth = 0; overlay.classList.remove('visible');
    handleLocalFiles(e.dataTransfer?.files);
  }});
}}

async function openPrNotesModal() {{
  if (!state.selectedId) return;
  document.getElementById('pr-notes-modal').classList.add('open');
  await refreshPrNotes();
}}

async function refreshPrNotes() {{
  if (!state.selectedId) return;
  const col = document.getElementById('pr-notes-collapsible').checked ? '1' : '0';
  const res = await apiGet(`/api/sessions/${{encodeURIComponent(state.selectedId)}}/pr-notes?collapsible=${{col}}`);
  document.getElementById('pr-notes-text').textContent = res.markdown || '';
}}

document.getElementById('pr-notes-collapsible').addEventListener('change', refreshPrNotes);
document.getElementById('btn-copy-pr-notes').addEventListener('click', async e => {{
  await navigator.clipboard.writeText(document.getElementById('pr-notes-text').textContent);
  e.target.textContent = 'Copied ✓';
  setTimeout(() => e.target.textContent = 'Copy for GitHub PR', 1600);
}});
document.getElementById('btn-install-local').addEventListener('click', () => {{
  document.getElementById('install-modal').classList.add('open');
}});
document.querySelectorAll('.copy-cmd-btn').forEach(btn => btn.addEventListener('click', async () => {{
  await navigator.clipboard.writeText(btn.dataset.cmd || '');
  btn.textContent = 'Copied ✓';
  setTimeout(() => btn.textContent = 'Copy', 1400);
}}));

// Demo quick-try buttons
document.getElementById('try-blame').addEventListener('click', () => openBlameModal('src/locks/redis_lock.py'));
document.getElementById('try-distill').addEventListener('click', () => openDistillModal('payment-api'));
document.getElementById('try-cjk').addEventListener('click', async () => {{
  const inp = document.getElementById('global-search');
  inp.value = '两阶段';
  state.query = '两阶段';
  await refreshList();
}});
document.getElementById('try-handoff').addEventListener('click', async () => {{
  await selectSession('claude:a91f4c20-8e31-41b2');
  await openHandoffModal();
}});

// Command Palette (Cmd+K / Ctrl+K)
let cmdActiveIdx = 0;
let cmdVisibleItems = [];

function buildCommandItems() {{
  const actions = [
    {{ cat: 'Action', label: 'Open Analytics, Budget Guardrail & Secret Audit', kbd: '', run: () => renderAnalytics() }},
    {{ cat: 'Action', label: 'Open Cross-Agent Prompt Library', kbd: '', run: () => openPromptsModal() }},
    {{ cat: 'Action', label: 'Open Cross-Agent Shell Command History', kbd: '', run: () => openCommandsModal() }},
    {{ cat: 'Action', label: 'Export Spend & Sessions CSV Ledger', kbd: '', run: () => downloadAnalyticsCsv() }},
    {{ cat: 'Action', label: 'Export Executive Telemetry Report (.html)', kbd: '', run: () => downloadAnalyticsReport() }},
    {{ cat: 'Action', label: 'Generate Cross-Agent Handoff Brief', kbd: 'h', run: () => openHandoffModal() }},
    {{ cat: 'Action', label: 'Generate GitHub PR "AI Context & Why" Notes', kbd: 'p', run: () => openPrNotesModal() }},
    {{ cat: 'Action', label: 'Distill Project Memory → AGENTS.md', kbd: 'd', run: () => openDistillModal() }},
    {{ cat: 'Action', label: 'Compare / Diff Two Sessions', kbd: 'c', run: () => openCompareModal() }},
    {{ cat: 'Action', label: 'Pin / Unpin Current Session', kbd: 's', run: () => document.getElementById('btn-pin-session')?.click() }},
    {{ cat: 'Filter', label: 'Toggle ★ Pinned Sessions Only', kbd: 'b', run: () => document.getElementById('btn-pinned-only').click() }},
    {{ cat: 'Filter', label: 'Toggle Errors-Only Sessions', kbd: 'f', run: () => document.getElementById('btn-errors-only').click() }},
    {{ cat: 'Export', label: 'Export Standalone Redacted HTML Replay', kbd: 'e', run: () => downloadReplayHtml() }},
    {{ cat: 'Export', label: 'Export Redacted Markdown (.md)', kbd: '', run: () => downloadMarkdown() }},
    {{ cat: 'Export', label: 'Export Structured JSON (session-loom/v1 .json)', kbd: '', run: () => downloadJson() }},
    {{ cat: 'Action', label: 'Copy Deep Link to Current View / Session', kbd: '', run: () => navigator.clipboard?.writeText(window.location.href) }},
    {{ cat: 'Action', label: 'Copy Native Resume / Teleport Command', kbd: 'r', run: () => copyResumeCommand() }},
    {{ cat: 'Theme', label: 'Toggle Dark Carbon / Warm Paper Theme', kbd: 't', run: () => document.getElementById('btn-theme').click() }},
  ];
  if (DEMO) {{
    actions.unshift({{ cat: 'Local', label: 'Drop / Open Your Own .jsonl / .json File (100% Local)', kbd: '', run: () => document.getElementById('local-file-input')?.click() }});
    actions.push({{ cat: 'Install', label: 'Run session-loom Locally (1-Command Sheet)', kbd: '', run: () => document.getElementById('install-modal').classList.add('open') }});
  }}
  const allTags = Array.from(new Set(state.sessions.flatMap(s => s.tags || []))).sort();
  for (const t of allTags) {{
    actions.push({{ cat: 'Tag', label: `Filter by #${{t}}`, kbd: '', run: () => toggleTagFilter(t) }});
  }}
  for (const s of state.sessions.slice(0, 40)) {{
    actions.push({{
      cat: s.agent,
      label: `${{s.pinned ? '★ ' : ''}}${{s.title}} · ${{s.project}}`,
      kbd: '',
      run: () => selectSession(s.id),
    }});
  }}
  return actions;
}}

function renderCommandPalette() {{
  const q = (document.getElementById('cmd-input').value || '').trim().toLowerCase();
  const terms = q ? q.split(/\\s+/).filter(Boolean) : [];
  const all = buildCommandItems();
  cmdVisibleItems = terms.length
    ? all.filter(it => {{
        const hay = `${{it.cat}} ${{it.label}}`.toLowerCase();
        return terms.every(tm => hay.includes(tm));
      }})
    : all.slice(0, 18);
  cmdActiveIdx = Math.min(cmdActiveIdx, Math.max(0, cmdVisibleItems.length - 1));
  const box = document.getElementById('cmd-list');
  if (!cmdVisibleItems.length) {{
    box.innerHTML = '<div class="empty" style="padding:24px">No matching commands or sessions.</div>';
    return;
  }}
  box.innerHTML = cmdVisibleItems.map((it, i) => `
    <div class="cmd-row ${{i === cmdActiveIdx ? 'active' : ''}}" data-cmd-idx="${{i}}">
      <div class="cmd-row-left">
        <span class="cmd-cat">${{esc(it.cat)}}</span>
        <span class="cmd-label">${{esc(it.label)}}</span>
      </div>
      ${{it.kbd ? `<span class="cmd-kbd">${{esc(it.kbd)}}</span>` : ''}}
    </div>`).join('');
  box.querySelectorAll('.cmd-row').forEach(row => row.addEventListener('click', () => {{
    const item = cmdVisibleItems[Number(row.dataset.cmdIdx)];
    document.getElementById('cmd-palette').classList.remove('open');
    if (item) item.run();
  }}));
}}

function openCommandPalette() {{
  const bd = document.getElementById('cmd-palette');
  bd.classList.add('open');
  const inp = document.getElementById('cmd-input');
  inp.value = '';
  cmdActiveIdx = 0;
  renderCommandPalette();
  setTimeout(() => inp.focus(), 10);
}}

function downloadAnalyticsReport() {{
  if (!DEMO) {{
    const q = state.analyticsSince ? `&since=${{encodeURIComponent(state.analyticsSince)}}` : '';
    window.location.href = '/api/report?format=html' + q;
    return;
  }}
  const html = (DEMO && DEMO.report_html) || '';
  if (!html) return;
  const blob = new Blob([html], {{ type: 'text/html;charset=utf-8' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'session-loom-report.html';
  a.click();
}}

function downloadAnalyticsCsv() {{
  if (!DEMO) {{
    const q = state.analyticsSince ? `?since=${{encodeURIComponent(state.analyticsSince)}}` : '';
    window.location.href = '/api/stats.csv' + q;
    return;
  }}
  const cutoff = demoSinceCutoff(state.analyticsSince || '');
  const rows = DEMO.sessions.filter(s => !cutoff || String(s.updated_at || '') >= cutoff);
  const escCsv = v => {{
    const s = String(v ?? '');
    return /[",\\n\\r]/.test(s) ? `"${{s.replace(/"/g, '""')}}"` : s;
  }};
  const header = ['session_id','updated_at','agent','model','project','title','turns','tool_calls','errors','input_tokens','output_tokens','cache_read_tokens','cache_write_tokens','total_tokens','cache_hit_ratio','estimated_cost_usd','cache_savings_usd'];
  const lines = [header.join(',')];
  for (const s of rows) {{
    const u = s.usage || {{}};
    lines.push([
      s.id, s.updated_at || '', s.agent || '', s.model || '', s.project || '', s.title || '',
      s.turn_count || 0, s.tool_call_count || 0, s.error_count || 0,
      u.input_tokens || 0, u.output_tokens || 0, u.cache_read_tokens || 0, u.cache_write_tokens || 0,
      u.total_tokens || 0, Number(u.cache_hit_ratio || 0).toFixed(4),
      Number(s.estimated_cost_usd || 0).toFixed(6), Number(s.cache_savings_usd || 0).toFixed(6),
    ].map(escCsv).join(','));
  }}
  const blob = new Blob([lines.join('\\n') + '\\n'], {{ type: 'text/csv;charset=utf-8' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'session-loom-spend.csv';
  a.click();
}}

document.getElementById('btn-cmd-palette').addEventListener('click', openCommandPalette);

let promptsCache = [];
let promptsCat = '';

async function openPromptsModal() {{
  document.getElementById('prompts-modal').classList.add('open');
  promptsCat = '';
  document.querySelectorAll('#prompts-cats .chip').forEach(c => c.classList.toggle('active', c.dataset.pcat === ''));
  document.getElementById('prompts-search').value = '';
  promptsCache = await apiGet('/api/prompts?limit=60');
  renderPromptsList();
}}

function renderPromptsList() {{
  const box = document.getElementById('prompts-body');
  const q = (document.getElementById('prompts-search').value || '').trim().toLowerCase();
  const filtered = (promptsCache || []).filter(p => (!promptsCat || p.category === promptsCat) && (!q || `${{p.prompt}} ${{p.project}} ${{p.agent}} ${{p.category}}`.toLowerCase().includes(q)));
  if (!filtered.length) {{
    box.innerHTML = '<div class="empty" style="padding:28px">No matching prompts found.</div>';
    return;
  }}
  box.innerHTML = filtered.map((p, idx) => `
    <div class="blame-card" style="margin-bottom:10px">
      <div class="blame-card-head">
        <span class="agent-tag" style="background:${{agentColor(p.agent)}}">${{esc(p.agent)}}</span>
        <span class="tc-kind">${{esc(p.category)}}</span>
        <span class="s-proj" style="flex:1">${{esc(p.project)}} · score ${{p.score}}</span>
        <button type="button" class="btn primary" data-copy-prompt="${{idx}}">Copy Prompt</button>
        <button type="button" class="btn" data-open-prompt-sess="${{esc(p.session_id)}}" data-open-prompt-turn="${{p.turn_index}}">Open Session</button>
      </div>
      <pre style="margin:8px 0 0;padding:10px;border-radius:7px;background:var(--bg);border:1px solid var(--border);font-size:12px;max-height:180px;overflow:auto">${{esc(p.prompt)}}</pre>
    </div>`).join('');
  box.querySelectorAll('[data-copy-prompt]').forEach(btn => btn.addEventListener('click', async () => {{
    const item = filtered[Number(btn.dataset.copyPrompt)];
    if (!item) return;
    await navigator.clipboard.writeText(item.prompt);
    btn.textContent = 'Copied ✓';
    setTimeout(() => btn.textContent = 'Copy Prompt', 1400);
  }}));
  box.querySelectorAll('[data-open-prompt-sess]').forEach(btn => btn.addEventListener('click', () => {{
    document.getElementById('prompts-modal').classList.remove('open');
    selectSession(btn.dataset.openPromptSess, Number(btn.dataset.openPromptTurn));
  }}));
}}

document.getElementById('btn-prompts').addEventListener('click', openPromptsModal);
document.getElementById('prompts-search').addEventListener('input', renderPromptsList);
document.querySelectorAll('#prompts-cats .chip').forEach(btn => btn.addEventListener('click', () => {{
  promptsCat = btn.dataset.pcat;
  document.querySelectorAll('#prompts-cats .chip').forEach(c => c.classList.toggle('active', c === btn));
  renderPromptsList();
}}));

let commandsCache = {{ total_executions: 0, unique_commands: 0, failed_executions: 0, commands: [] }};
let commandsStatus = '';

async function openCommandsModal() {{
  document.getElementById('commands-modal').classList.add('open');
  commandsStatus = '';
  document.querySelectorAll('#commands-status .chip').forEach(c => c.classList.toggle('active', c.dataset.cstat === ''));
  document.getElementById('commands-search').value = '';
  commandsCache = await apiGet('/api/commands?limit=80');
  renderCommandsList();
}}

function renderCommandsList() {{
  const box = document.getElementById('commands-body');
  const sum = document.getElementById('commands-summary');
  const q = (document.getElementById('commands-search').value || '').trim().toLowerCase();
  const all = (commandsCache && commandsCache.commands) || [];
  const filtered = all.filter(c => {{
    if (commandsStatus === 'failed' && !(c.error_runs > 0)) return false;
    if (commandsStatus === 'succeeded' && !(c.ok_runs > 0)) return false;
    if (q && !`${{c.command}} ${{(c.projects||[]).join(' ')}} ${{(c.agents||[]).join(' ')}}`.toLowerCase().includes(q)) return false;
    return true;
  }});
  if (sum) sum.textContent = `${{filtered.length}} unique · ${{commandsCache.total_executions || 0}} runs · ${{commandsCache.failed_executions || 0}} err`;
  if (!filtered.length) {{
    box.innerHTML = '<div class="empty" style="padding:28px">No matching shell commands found.</div>';
    return;
  }}
  box.innerHTML = filtered.map((c, idx) => {{
    const rate = Math.round((c.success_rate || 0) * 100);
    const rateCol = c.error_runs > 0 ? (c.ok_runs > 0 ? 'var(--warn)' : 'var(--err)') : 'var(--ok)';
    const agBadges = (c.agents || []).slice(0, 3).map(ag => `<span class="agent-tag" style="background:${{agentColor(ag)}}">${{esc(ag)}}</span>`).join('');
    const errLine = c.last_error_preview ? `<div style="margin-top:6px;font-family:var(--mono);font-size:11px;color:var(--err);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">Last error: ${{esc(c.last_error_preview)}}</div>` : '';
    return `
      <div class="blame-card" style="margin-bottom:10px">
        <div class="blame-card-head">
          ${{agBadges}}
          <span class="tc-kind" style="color:${{rateCol}}">×${{c.runs}} · ${{rate}}% ok${{c.error_runs ? ` · ${{c.error_runs}} err` : ''}}</span>
          <span class="s-proj" style="flex:1">${{esc((c.projects || []).slice(0, 2).join(', '))}}</span>
          <button type="button" class="btn primary" data-copy-cmd="${{idx}}">Copy Command</button>
          <button type="button" class="btn" data-open-cmd-sess="${{esc(c.last_session_id)}}" data-open-cmd-turn="${{c.last_turn_index}}">Open Turn</button>
        </div>
        <pre style="margin:8px 0 0;padding:10px;border-radius:7px;background:var(--bg);border:1px solid var(--border);font-size:12px;max-height:140px;overflow:auto">${{esc(c.command)}}</pre>
        ${{errLine}}
      </div>`;
  }}).join('');
  box.querySelectorAll('[data-copy-cmd]').forEach(btn => btn.addEventListener('click', async () => {{
    const item = filtered[Number(btn.dataset.copyCmd)];
    if (!item) return;
    await navigator.clipboard.writeText(item.command);
    btn.textContent = 'Copied ✓';
    setTimeout(() => btn.textContent = 'Copy Command', 1400);
  }}));
  box.querySelectorAll('[data-open-cmd-sess]').forEach(btn => btn.addEventListener('click', () => {{
    document.getElementById('commands-modal').classList.remove('open');
    selectSession(btn.dataset.openCmdSess, Number(btn.dataset.openCmdTurn));
  }}));
}}

document.getElementById('btn-commands').addEventListener('click', openCommandsModal);
document.getElementById('commands-search').addEventListener('input', renderCommandsList);
document.querySelectorAll('#commands-status .chip').forEach(btn => btn.addEventListener('click', () => {{
  commandsStatus = btn.dataset.cstat;
  document.querySelectorAll('#commands-status .chip').forEach(c => c.classList.toggle('active', c === btn));
  renderCommandsList();
}}));
document.getElementById('cmd-input').addEventListener('input', () => {{ cmdActiveIdx = 0; renderCommandPalette(); }});
document.getElementById('cmd-input').addEventListener('keydown', e => {{
  if (e.key === 'ArrowDown') {{
    e.preventDefault();
    if (cmdVisibleItems.length) {{ cmdActiveIdx = (cmdActiveIdx + 1) % cmdVisibleItems.length; renderCommandPalette(); }}
  }} else if (e.key === 'ArrowUp') {{
    e.preventDefault();
    if (cmdVisibleItems.length) {{ cmdActiveIdx = (cmdActiveIdx - 1 + cmdVisibleItems.length) % cmdVisibleItems.length; renderCommandPalette(); }}
  }} else if (e.key === 'Enter') {{
    e.preventDefault();
    const item = cmdVisibleItems[cmdActiveIdx];
    document.getElementById('cmd-palette').classList.remove('open');
    if (item) item.run();
  }}
}});

document.addEventListener('keydown', e => {{
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {{
    e.preventDefault();
    const bd = document.getElementById('cmd-palette');
    if (bd.classList.contains('open')) bd.classList.remove('open');
    else openCommandPalette();
    return;
  }}
  const inInput = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName);
  if (e.key === '/' && !inInput) {{
    e.preventDefault();
    document.getElementById('global-search').focus();
    return;
  }}
  if (e.key === 'Escape') {{
    document.querySelectorAll('.modal-backdrop.open').forEach(m => m.classList.remove('open'));
    if (inInput) document.activeElement.blur();
    return;
  }}
  if (inInput) return;
  if (e.key === 't') document.getElementById('btn-theme').click();
  else if (e.key === 'b') document.getElementById('btn-pinned-only').click();
  else if (e.key === 's') document.getElementById('btn-pin-session')?.click();
  else if (e.key === 'f') document.getElementById('btn-errors-only').click();
  else if (e.key === 'h') openHandoffModal();
  else if (e.key === 'p') openPrNotesModal();
  else if (e.key === 'd') openDistillModal();
  else if (e.key === 'c') openCompareModal();
  else if (e.key === 'r') copyResumeCommand();
  else if (e.key === '?') document.getElementById('help-modal').classList.toggle('open');
  else if (e.key === 'e') downloadReplayHtml();
  else if (e.key === 'j' || e.key === 'k') {{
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
