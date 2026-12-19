"""Standalone single-file redacted HTML session replay exporter."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .handoff import generate_handoff
from .models import Session
from .pricing import estimate_cache_savings_usd
from .redactor import redact_text

if TYPE_CHECKING:
    from .store import SessionStore


def redact_session_payload(session: Session, *, redact: bool = True) -> tuple[dict[str, Any], int]:
    """Return a JSON-serializable session dict plus total secret redaction count."""
    total_redactions = 0

    def _c(s: str) -> str:
        nonlocal total_redactions
        if not redact:
            return s
        res = redact_text(s, anonymize_home=True)
        total_redactions += res.redactions
        return res.text

    raw = session.to_dict()
    raw["title"] = _c(raw["title"])
    raw["cwd"] = _c(raw["cwd"])
    raw["source_path"] = _c(raw["source_path"])
    raw["files_edited"] = [_c(p) for p in raw["files_edited"]]
    raw["files_read"] = [_c(p) for p in raw["files_read"]]
    raw["commands_run"] = [_c(c) for c in raw["commands_run"]]
    for turn in raw["turns"]:
        turn["text"] = _c(turn["text"])
        turn["thinking"] = _c(turn["thinking"])
        for tc in turn["tool_calls"]:
            tc["arguments_preview"] = _c(tc["arguments_preview"])
            tc["output_preview"] = _c(tc["output_preview"])
            tc["file_path"] = _c(tc["file_path"])
            tc["command"] = _c(tc["command"])
    return raw, total_redactions


def export_json(session: Session, *, redact: bool = True) -> str:
    """Export an auto-redacted, portable JSON transcript for pipelines and evals."""
    payload, redaction_count = redact_session_payload(session, redact=redact)
    envelope = {
        "schema": "session-loom/v1",
        "secrets_redacted": redaction_count,
        "session": payload,
    }
    return json.dumps(envelope, indent=2, ensure_ascii=False) + "\n"


def export_markdown(
    session: Session,
    *,
    redact: bool = True,
    annotation: dict[str, Any] | None = None,
) -> str:
    """Export an auto-redacted, Obsidian/GitHub-ready Markdown transcript."""
    payload, redaction_count = redact_session_payload(session, redact=redact)
    u = payload["usage"]
    ann = annotation or {}
    ann_pinned = bool(ann.get("pinned", False))
    ann_tags = list(ann.get("tags") or [])
    ann_note = str(ann.get("note") or "").strip()
    lines = [
        "---",
        f'session_id: "{payload["id"]}"',
        f'agent: "{payload["agent"]}"',
        f'project: "{payload["project"]}"',
        f'model: "{payload["model"]}"',
        f'updated_at: "{payload["updated_at"]}"',
        f"turns: {payload['turn_count']}",
        f"total_tokens: {u['total_tokens']}",
        f"estimated_cost_usd: {payload['estimated_cost_usd']}",
        f"secrets_redacted: {redaction_count}",
    ]
    if ann_pinned:
        lines.append("pinned: true")
    if ann_tags:
        lines.append("tags:")
        lines.extend(f"  - {t}" for t in ann_tags)
    if ann_note:
        safe_note = redact_text(ann_note, anonymize_home=True).text.replace('"', '\\"') if redact else ann_note.replace('"', '\\"')
        lines.append(f'note: "{safe_note}"')
    lines.extend(
        [
            "---",
            "",
            f"# {payload['title'] or payload['id']}",
            "",
            f"- **Agent**: `{payload['agent']}` · **Project**: `{payload['project']}` · **Model**: `{payload['model'] or 'n/a'}`",
            f"- **Tokens**: {u['total_tokens']:,} (cache hit {u['cache_hit_ratio'] * 100:.1f}%) · **Est. Cost**: `${payload['estimated_cost_usd']:.4f}`",
            "",
        ]
    )
    if ann_note:
        lines.append(f"> **Note**: {redact_text(ann_note, anonymize_home=True).text if redact else ann_note}")
        lines.append("")
    if payload["files_edited"]:
        lines.append("## Files Edited")
        lines.extend(f"- `{p}`" for p in payload["files_edited"])
        lines.append("")
    lines.append("## Transcript")
    for t in payload["turns"]:
        lines.append("")
        lines.append(f"### Turn #{t['index'] + 1} · {t['role'].upper()} ({t['timestamp'] or 'n/a'})")
        if t["text"]:
            lines.append("")
            lines.append(t["text"])
        if t["thinking"]:
            lines.append("")
            lines.append("<details><summary>Thinking / Reasoning</summary>")
            lines.append("")
            lines.append("```text")
            lines.append(t["thinking"])
            lines.append("```")
            lines.append("</details>")
        for tc in t["tool_calls"]:
            err = " **[ERROR]**" if tc["is_error"] else ""
            lines.append(f"- `{tc['name']}` (`{tc['kind']}`): `{tc['arguments_preview']}`{err}")
            if tc["output_preview"]:
                lines.append(f"  > {tc['output_preview'].splitlines()[0][:200]}")
    lines.append("")
    return "\n".join(lines)


def _safe_slug(raw: str, fallback: str = "unknown") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", (raw or "").strip()).strip("-.")
    return cleaned[:48] or fallback


def export_collection(
    store: SessionStore,
    output_dir: Path,
    *,
    fmt: str = "markdown",
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
    pinned_only: bool = False,
    tag: str | None = None,
    limit: int = 500,
    redact: bool = True,
) -> dict[str, Any]:
    """Bulk-export sessions into an Obsidian/knowledge-base directory with an INDEX.md MOC."""
    summaries = store.list_sessions(
        agent=agent,
        project=project,
        since=since,
        pinned_only=pinned_only,
        tag=tag,
        limit=limit,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    ext = "json" if fmt == "json" else ("html" if fmt == "html" else "md")

    by_project: dict[str, list[dict[str, Any]]] = {}
    exported = 0

    for item in summaries:
        sess = store.get_session(str(item["id"]))
        if sess is None:
            continue
        proj_slug = _safe_slug(sess.project, "unknown")
        date_prefix = (sess.updated_at or "undated")[:10]
        raw_sid = sess.id.split(":", 1)[-1]
        short_id = _safe_slug(raw_sid[:12], "session")
        rel_path = Path(proj_slug) / f"{date_prefix}_{sess.agent}_{short_id}.{ext}"
        dest = output_dir / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)

        ann = {
            "pinned": bool(item.get("pinned", False)),
            "tags": list(item.get("tags") or []),
            "note": str(item.get("note") or ""),
        }
        if fmt == "json":
            content = export_json(sess, redact=redact)
        elif fmt == "html":
            content = export_standalone_html(sess, redact=redact)
        else:
            content = export_markdown(sess, redact=redact, annotation=ann)

        dest.write_text(content, encoding="utf-8")
        exported += 1
        by_project.setdefault(sess.project or "(unknown)", []).append(
            {
                "id": sess.id,
                "agent": sess.agent,
                "title": redact_text(sess.title, anonymize_home=True).text if redact else sess.title,
                "updated_at": sess.updated_at,
                "pinned": ann["pinned"],
                "tags": ann["tags"],
                "rel_path": rel_path.as_posix(),
                "total_tokens": sess.usage.total_tokens,
                "estimated_cost_usd": round(sess.estimated_cost_usd, 4),
            }
        )

    moc_lines = [
        f"# AI Coding Sessions Index ({exported} sessions)",
        "",
        "_Auto-exported & secret-redacted by `session-loom` — ready for Obsidian, Logseq, or Git._",
        "",
    ]
    for proj_name in sorted(by_project.keys()):
        entries = by_project[proj_name]
        moc_lines.append(f"## {proj_name} ({len(entries)})")
        moc_lines.append("")
        for e in entries:
            star = "★ " if e["pinned"] else ""
            tags_s = (" " + " ".join(f"`#{t}`" for t in e["tags"])) if e["tags"] else ""
            date_s = (e["updated_at"] or "")[:10]
            moc_lines.append(
                f"- {star}[{e['title'] or e['id']}]({e['rel_path']}) "
                f"— `{e['agent']}` · {date_s} · `${e['estimated_cost_usd']:.2f}`{tags_s}"
            )
        moc_lines.append("")

    index_path = output_dir / "INDEX.md"
    index_path.write_text("\n".join(moc_lines), encoding="utf-8")

    return {
        "output_dir": str(output_dir),
        "index_path": str(index_path),
        "format": fmt,
        "exported_sessions": exported,
        "projects": len(by_project),
    }


def export_standalone_html(session: Session, *, redact: bool = True) -> str:
    """Render a completely self-contained, redacted, studio-grade interactive HTML session replay."""
    payload, redaction_count = redact_session_payload(session, redact=redact)
    payload["cache_savings_usd"] = round(estimate_cache_savings_usd(session.model, session.usage), 4)
    handoff_md = generate_handoff(session, redact=redact)
    safe_title = html.escape(payload["title"] or session.id)
    # Escape </script> so embedded JSON can never break out of the script tag.
    embedded_json = json.dumps(
        {
            "session": payload,
            "handoff": handoff_md,
            "redactions": redaction_count,
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{safe_title} — session-loom replay</title>
<style>
:root {{
  --bg: #0b0e14; --panel: #131822; --panel-2: #1a2130; --border: #252f42;
  --text: #e6edf3; --text-2: #b6c2d3; --muted: #8492a6; --accent: #3b82f6;
  --ok: #10b981; --err: #ef4444; --warn: #f59e0b;
  --code-bg: #0d1118; --mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
}}
html[data-theme="light"] {{
  --bg: #faf8f5; --panel: #ffffff; --panel-2: #f3efe8; --border: #e2dcd2;
  --text: #1c2128; --text-2: #424a53; --muted: #656d76; --accent: #2563eb;
  --ok: #059669; --err: #dc2626; --warn: #d97706; --code-bg: #f4f1ea;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 14px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, sans-serif; background: var(--bg); color: var(--text); }}
.wrap {{ max-width: 980px; margin: 0 auto; padding: 26px 20px 64px; }}
header {{ border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 18px; }}
.top-row {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }}
.eyebrow {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; font-size: 12px; color: var(--muted); }}
.pill {{ display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px; font-weight: 700; font-size: 11px; letter-spacing: .04em; text-transform: uppercase; background: rgba(59,130,246,0.16); color: var(--accent); border: 1px solid rgba(59,130,246,0.35); }}
.pill.redact {{ background: rgba(16,185,129,0.14); color: var(--ok); border-color: rgba(16,185,129,0.35); }}
h1 {{ margin: 10px 0 6px; font-size: 21px; line-height: 1.3; letter-spacing: -0.02em; overflow-wrap: anywhere; }}
.sub-meta {{ font-family: var(--mono); font-size: 11.5px; color: var(--muted); display: flex; gap: 6px 14px; flex-wrap: wrap; }}
.meta {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(126px, 1fr)); gap: 8px; margin: 14px 0; }}
.stat {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 9px 12px; }}
.stat .k {{ font-size: 10.5px; color: var(--muted); text-transform: uppercase; letter-spacing: .05em; }}
.stat .v {{ font-size: 17px; font-weight: 700; margin-top: 2px; font-family: var(--mono); }}
.files-strip {{ display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin: 8px 0 12px; }}
.files-lbl {{ font-size: 11px; color: var(--muted); font-weight: 600; }}
.file-chip {{ font-family: var(--mono); font-size: 11px; padding: 2px 8px; border-radius: 999px; background: var(--panel-2); border: 1px solid var(--border); color: var(--ok); }}
.toolbar {{ display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin: 12px 0 0; }}
.btn {{ background: var(--panel-2); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 6px 11px; cursor: pointer; font-size: 12px; font-weight: 600; transition: border-color .15s; }}
.btn:hover {{ border-color: var(--accent); }}
.btn.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
.tab {{ background: var(--panel); color: var(--text-2); border: 1px solid var(--border); border-radius: 7px; padding: 5px 10px; cursor: pointer; font-size: 12px; font-weight: 600; }}
.tab.active {{ border-color: var(--accent); color: var(--accent); background: rgba(59,130,246,0.12); }}
input.filter {{ flex: 1; min-width: 180px; background: var(--panel); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 6px 11px; font-size: 12.5px; }}
input.filter:focus {{ outline: none; border-color: var(--accent); }}
.turn {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; margin-bottom: 12px; scroll-margin-top: 16px; }}
.turn.user {{ border-left: 3px solid var(--accent); }}
.turn.assistant {{ border-left: 3px solid var(--ok); }}
.turn:target {{ box-shadow: 0 0 0 2px var(--accent); }}
.turn-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 11.5px; color: var(--muted); margin-bottom: 8px; font-family: var(--mono); }}
.role {{ font-weight: 700; text-transform: uppercase; letter-spacing: .04em; color: var(--text); text-decoration: none; }}
.role:hover {{ color: var(--accent); }}
.turn-md {{ color: var(--text); line-height: 1.62; overflow-wrap: anywhere; }}
.turn-md p {{ margin: 0 0 8px; }}
.turn-md p:last-child {{ margin-bottom: 0; }}
.turn-md h2, .turn-md h3, .turn-md h4 {{ margin: 10px 0 6px; line-height: 1.3; }}
.turn-md ul {{ margin: 4px 0 8px; padding-left: 20px; }}
.turn-md code {{ font-family: var(--mono); font-size: 12px; background: var(--panel-2); border: 1px solid var(--border); padding: 1px 5px; border-radius: 5px; }}
.code-wrap {{ margin: 8px 0; border: 1px solid var(--border); border-radius: 9px; overflow: hidden; background: var(--code-bg); }}
.code-bar {{ display: flex; justify-content: space-between; align-items: center; padding: 4px 10px; background: var(--panel-2); border-bottom: 1px solid var(--border); font-family: var(--mono); font-size: 11px; color: var(--muted); }}
.code-wrap pre {{ margin: 0; padding: 10px 12px; overflow: auto; font-family: var(--mono); font-size: 12px; line-height: 1.5; }}
.code-wrap pre code {{ background: transparent; border: 0; padding: 0; }}
.mini-btn {{ background: var(--panel); color: var(--text-2); border: 1px solid var(--border); border-radius: 5px; padding: 2px 7px; font-size: 11px; cursor: pointer; font-family: var(--mono); }}
.mini-btn:hover {{ border-color: var(--accent); color: var(--text); }}
details.thinking {{ margin-top: 10px; background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; }}
details.thinking summary {{ cursor: pointer; font-size: 12px; color: var(--muted); font-weight: 600; }}
.tools {{ display: flex; flex-direction: column; gap: 6px; margin-top: 10px; }}
.tc {{ background: var(--code-bg); border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; font-family: var(--mono); font-size: 12px; }}
.tc.err {{ border-color: rgba(239,68,68,0.55); background: rgba(239,68,68,0.08); }}
.tc-head {{ display: flex; gap: 8px; align-items: center; min-width: 0; }}
.tc-kind {{ font-size: 10px; text-transform: uppercase; padding: 1px 5px; border-radius: 4px; background: var(--panel-2); color: var(--muted); border: 1px solid var(--border); }}
.tc-name {{ font-weight: 700; color: var(--accent); }}
.tc-arg {{ color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; min-width: 0; }}
.tc-out {{ margin-top: 6px; color: var(--text-2); white-space: pre-wrap; word-break: break-word; max-height: 180px; overflow: auto; font-size: 11.5px; }}
.handoff-box {{ display: none; background: var(--panel); border: 1px solid var(--accent); border-radius: 12px; padding: 14px; margin-top: 14px; }}
.handoff-box.open {{ display: block; }}
.handoff-box pre {{ margin: 0; white-space: pre-wrap; font-family: var(--mono); font-size: 12px; max-height: 360px; overflow: auto; }}
footer {{ margin-top: 32px; color: var(--muted); font-size: 12px; text-align: center; }}
footer a {{ color: var(--accent); text-decoration: none; font-weight: 600; }}
footer a:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="top-row">
      <div class="eyebrow">
        <span class="pill" id="agent-pill"></span>
        <span class="pill redact" id="redact-pill"></span>
        <span id="session-id-lbl" style="font-family:var(--mono)"></span>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap">
        <button class="btn primary" id="copy-handoff">Copy Handoff</button>
        <button class="btn" id="toggle-handoff">Preview Handoff</button>
        <button class="btn" id="btn-theme">Light Theme</button>
      </div>
    </div>
    <h1 id="title"></h1>
    <div class="sub-meta" id="meta-line"></div>
    <div class="meta" id="stats"></div>
    <div class="files-strip" id="files-strip" style="display:none"></div>
    <div class="toolbar">
      <button type="button" class="tab active" data-tf="all" id="tab-all">All Turns</button>
      <button type="button" class="tab" data-tf="user">User Prompts</button>
      <button type="button" class="tab" data-tf="tools">With Tools</button>
      <button type="button" class="tab" data-tf="errors" id="tab-err">Errors</button>
      <button type="button" class="btn" id="btn-toggle-details">Expand Details</button>
      <input class="filter" id="q" type="search" placeholder="Filter turns, tools, files, or errors…" />
    </div>
    <div class="handoff-box" id="handoff-box"><pre id="handoff-pre"></pre></div>
  </header>
  <main id="turns"></main>
  <footer>Generated locally by <a href="https://github.com/lostxiaoq/session-loom" target="_blank" rel="noopener">session-loom</a> — zero cloud upload, 16-pattern automatic secret redaction.</footer>
</div>
<script id="loom-data" type="application/json">{embedded_json}</script>
<script>
const data = JSON.parse(document.getElementById('loom-data').textContent);
const s = data.session;
const esc = x => String(x||'').replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));
const fmtNum = n => n >= 1e6 ? (n/1e6).toFixed(2)+'M' : n >= 1e3 ? (n/1e3).toFixed(1)+'K' : String(n||0);

document.getElementById('agent-pill').textContent = s.agent;
document.getElementById('redact-pill').textContent = data.redactions > 0 ? (data.redactions === 1 ? '1 secret redacted' : data.redactions + ' secrets redacted') : 'secret-checked';
document.getElementById('session-id-lbl').textContent = s.id || '';
document.getElementById('title').textContent = s.title || s.id;
document.getElementById('meta-line').innerHTML = [
  s.project ? `<span>Project: <strong>${{esc(s.project)}}</strong></span>` : '',
  s.git_branch ? `<span>Branch: <strong>${{esc(s.git_branch)}}</strong></span>` : '',
  s.model ? `<span>Model: <strong>${{esc(s.model)}}</strong></span>` : '',
  s.updated_at ? `<span>Updated: ${{esc(s.updated_at)}}</span>` : '',
].filter(Boolean).join('');
document.getElementById('handoff-pre').textContent = data.handoff;
document.getElementById('tab-all').textContent = `All Turns (${{s.turn_count || (s.turns||[]).length}})`;
document.getElementById('tab-err').textContent = `Errors (${{s.error_count || 0}})`;

const stats = [
  ['Turns', s.turn_count],
  ['Tool Calls', s.tool_call_count],
  ['Total Tokens', fmtNum(s.usage.total_tokens)],
  ['Cache Hit', Math.round((s.usage.cache_hit_ratio||0)*100)+'%'],
  ['Est. API Cost', '$'+(s.estimated_cost_usd||0).toFixed(3)],
  ['Cache Saved', '$'+(s.cache_savings_usd||0).toFixed(3), 'color:var(--ok)'],
];
document.getElementById('stats').innerHTML = stats.map(([k,v,st]) =>
  `<div class="stat"><div class="k">${{k}}</div><div class="v"${{st ? ` style="${{st}}"` : ''}}>${{v}}</div></div>`
).join('');

if (s.files_edited && s.files_edited.length) {{
  const fs = document.getElementById('files-strip');
  fs.style.display = 'flex';
  fs.innerHTML = '<span class="files-lbl">Edited files:</span>' + s.files_edited.map(f => `<span class="file-chip">✎ ${{esc(f)}}</span>`).join('');
}}

function renderMd(raw) {{
  const text = String(raw || '');
  const blocks = [];
  const withPlaceholders = text.replace(/```([a-zA-Z0-9_+-]*)\\n([\\s\\S]*?)```/g, (_, lang, code) => {{
    const idx = blocks.length;
    blocks.push(`<div class="code-wrap"><div class="code-bar"><span>${{esc(lang || 'code')}}</span><button type="button" class="mini-btn code-copy">Copy</button></div><pre><code>${{esc(code.replace(/\\n$/, ''))}}</code></pre></div>`);
    return `@@CODEBLOCK_${{idx}}@@`;
  }});
  const lines = esc(withPlaceholders).split(/\\r?\\n/);
  const out = [];
  let inList = false;
  const inline = ln => ln
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\\*\\*([^*]+)\\*\\*/g, '<strong>$1</strong>');
  for (const ln of lines) {{
    const cb = ln.match(/^@@CODEBLOCK_(\\d+)@@$/);
    if (cb) {{
      if (inList) {{ out.push('</ul>'); inList = false; }}
      out.push(blocks[Number(cb[1])]);
      continue;
    }}
    const li = ln.match(/^\\s*[-*]\\s+(.+)$/);
    if (li) {{
      if (!inList) {{ out.push('<ul>'); inList = true; }}
      out.push(`<li>${{inline(li[1])}}</li>`);
      continue;
    }}
    if (inList) {{ out.push('</ul>'); inList = false; }}
    const hm = ln.match(/^(#{{1,3}})\\s+(.+)$/);
    if (hm) {{
      const lvl = Math.min(4, hm[1].length + 1);
      out.push(`<h${{lvl}}>${{inline(hm[2])}}</h${{lvl}}>`);
    }} else if (ln.trim()) {{
      out.push(`<p>${{inline(ln)}}</p>`);
    }}
  }}
  if (inList) out.push('</ul>');
  return `<div class="turn-md">${{out.join('')}}</div>`;
}}

let activeFilter = 'all';
let expandedAll = false;

function renderTurns() {{
  const low = (document.getElementById('q').value || '').trim().toLowerCase();
  const root = document.getElementById('turns');
  const htmlParts = [];
  for (const t of (s.turns || [])) {{
    const tcs = t.tool_calls || [];
    if (activeFilter === 'user' && t.role !== 'user') continue;
    if (activeFilter === 'tools' && tcs.length === 0) continue;
    if (activeFilter === 'errors' && !tcs.some(c => c.is_error)) continue;
    const blob = [t.text, t.thinking, ...tcs.map(c => c.name+' '+c.arguments_preview+' '+c.output_preview)].join(' ').toLowerCase();
    if (low && !blob.includes(low)) continue;
    const toolsHtml = tcs.map(tc => `
      <div class="tc ${{tc.is_error ? 'err' : ''}}">
        <div class="tc-head">
          <span class="tc-kind">${{esc(tc.kind || 'tool')}}</span>
          <span class="tc-name">${{esc(tc.name)}}</span>
          <span class="tc-arg">${{esc(tc.arguments_preview)}}</span>
          ${{tc.is_error ? '<span style="color:var(--err);font-weight:700">ERR</span>' : ''}}
        </div>
        ${{tc.output_preview ? `<div class="tc-out">${{esc(tc.output_preview)}}</div>` : ''}}
      </div>`).join('');
    const thinkHtml = t.thinking ? `<details class="thinking"${{expandedAll ? ' open' : ''}}><summary>Reasoning / Thinking (${{t.thinking.length}} chars)</summary><pre style="margin:6px 0 0;white-space:pre-wrap;font-family:inherit;color:var(--text-2)">${{esc(t.thinking)}}</pre></details>` : '';
    const tok = t.usage && t.usage.total_tokens ? `${{fmtNum(t.usage.total_tokens)}} tok` : '';
    htmlParts.push(`
      <article class="turn ${{esc(t.role)}}" id="turn-${{t.index}}">
        <div class="turn-head">
          <a class="role" href="#turn-${{t.index}}">#${{t.index+1}} · ${{esc(t.role)}}</a>
          <span style="display:inline-flex;align-items:center;gap:8px">
            <span>${{[t.model, tok, t.timestamp].filter(Boolean).map(esc).join(' · ')}}</span>
            <button type="button" class="mini-btn turn-copy" data-tidx="${{t.index}}">Copy</button>
          </span>
        </div>
        ${{t.text ? renderMd(t.text) : ''}}
        ${{thinkHtml}}
        ${{toolsHtml ? `<div class="tools">${{toolsHtml}}</div>` : ''}}
      </article>`);
  }}
  root.innerHTML = htmlParts.join('') || '<p style="color:var(--muted)">No matching turns.</p>';
  root.querySelectorAll('.code-copy').forEach(btn => btn.addEventListener('click', async () => {{
    const code = btn.closest('.code-wrap')?.querySelector('pre code')?.textContent || '';
    if (!code || !navigator.clipboard) return;
    await navigator.clipboard.writeText(code);
    btn.textContent = 'Copied ✓';
    setTimeout(() => btn.textContent = 'Copy', 1400);
  }}));
  root.querySelectorAll('.turn-copy').forEach(btn => btn.addEventListener('click', async () => {{
    const t = (s.turns || []).find(x => x.index === Number(btn.dataset.tidx));
    if (!t || !navigator.clipboard) return;
    await navigator.clipboard.writeText(t.text || '');
    btn.textContent = 'Copied ✓';
    setTimeout(() => btn.textContent = 'Copy', 1400);
  }}));
}}

renderTurns();
document.getElementById('q').addEventListener('input', renderTurns);
document.querySelectorAll('[data-tf]').forEach(btn => btn.addEventListener('click', () => {{
  activeFilter = btn.dataset.tf;
  document.querySelectorAll('[data-tf]').forEach(b => b.classList.toggle('active', b === btn));
  renderTurns();
}}));
document.getElementById('btn-toggle-details').addEventListener('click', e => {{
  expandedAll = !expandedAll;
  document.querySelectorAll('#turns details').forEach(d => {{ d.open = expandedAll; }});
  e.target.textContent = expandedAll ? 'Collapse Details' : 'Expand Details';
}});
document.getElementById('btn-theme').addEventListener('click', e => {{
  const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
  document.documentElement.dataset.theme = next;
  e.target.textContent = next === 'light' ? 'Dark Theme' : 'Light Theme';
}});
document.getElementById('toggle-handoff').addEventListener('click', () => {{
  document.getElementById('handoff-box').classList.toggle('open');
}});
document.getElementById('copy-handoff').addEventListener('click', async e => {{
  if (!navigator.clipboard) return;
  await navigator.clipboard.writeText(data.handoff);
  e.target.textContent = 'Copied Handoff ✓';
  setTimeout(() => e.target.textContent = 'Copy Handoff', 1800);
}});
</script>
</body>
</html>
"""
