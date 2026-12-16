"""Standalone single-file redacted HTML session replay exporter."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .handoff import generate_handoff
from .models import Session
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
    """Render a completely self-contained, redacted, interactive HTML session replay."""
    payload, redaction_count = redact_session_payload(session, redact=redact)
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
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{safe_title} — session-loom replay</title>
<style>
:root {{
  --bg: #0f1115; --panel: #161922; --panel-2: #1c202c; --border: #272c3a;
  --text: #e6e8ee; --muted: #939bb0; --accent: #3b82f6; --ok: #10b981;
  --err: #ef4444; --warn: #f59e0b; --mono: ui-monospace, SFMono-Regular, Menlo, monospace;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 14px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: var(--bg); color: var(--text); }}
.wrap {{ max-width: 980px; margin: 0 auto; padding: 28px 20px 64px; }}
header {{ border-bottom: 1px solid var(--border); padding-bottom: 18px; margin-bottom: 20px; }}
.eyebrow {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; font-size: 12px; color: var(--muted); }}
.pill {{ display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px; font-weight: 600; font-size: 11px; letter-spacing: .03em; text-transform: uppercase; background: #1e293b; color: #93c5fd; border: 1px solid #334155; }}
.pill.redact {{ background: #102a22; color: #6ee7b7; border-color: #14532d; }}
h1 {{ margin: 10px 0 6px; font-size: 22px; line-height: 1.3; }}
.meta {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 16px 0; }}
.stat {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }}
.stat .k {{ font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }}
.stat .v {{ font-size: 18px; font-weight: 650; margin-top: 2px; font-family: var(--mono); }}
.toolbar {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 14px 0 20px; }}
.btn {{ background: var(--panel-2); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 7px 12px; cursor: pointer; font-size: 12px; font-weight: 600; }}
.btn:hover {{ border-color: var(--accent); }}
.btn.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
input.filter {{ flex: 1; min-width: 200px; background: var(--panel); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 7px 12px; font-size: 13px; }}
.turn {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; margin-bottom: 12px; }}
.turn.user {{ border-left: 3px solid var(--accent); }}
.turn.assistant {{ border-left: 3px solid var(--ok); }}
.turn-head {{ display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: var(--muted); margin-bottom: 8px; }}
.role {{ font-weight: 700; text-transform: uppercase; letter-spacing: .04em; color: var(--text); }}
pre.body {{ margin: 0; white-space: pre-wrap; word-break: break-word; font-family: inherit; }}
details.thinking {{ margin-top: 10px; background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; }}
details.thinking summary {{ cursor: pointer; font-size: 12px; color: var(--muted); font-weight: 600; }}
.tools {{ display: flex; flex-direction: column; gap: 6px; margin-top: 10px; }}
.tc {{ background: #12151d; border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; font-family: var(--mono); font-size: 12px; }}
.tc.err {{ border-color: #7f1d1d; background: #1e1316; }}
.tc-head {{ display: flex; gap: 8px; align-items: center; }}
.tc-name {{ font-weight: 700; color: #93c5fd; }}
.tc-arg {{ color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }}
.tc-out {{ margin-top: 6px; color: var(--muted); white-space: pre-wrap; word-break: break-word; max-height: 160px; overflow: auto; }}
.handoff-box {{ display: none; background: var(--panel); border: 1px solid var(--accent); border-radius: 12px; padding: 14px; margin-bottom: 18px; }}
.handoff-box.open {{ display: block; }}
.handoff-box pre {{ margin: 0; white-space: pre-wrap; font-family: var(--mono); font-size: 12px; max-height: 360px; overflow: auto; }}
footer {{ margin-top: 32px; color: var(--muted); font-size: 12px; text-align: center; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="eyebrow">
      <span class="pill" id="agent-pill"></span>
      <span class="pill redact" id="redact-pill"></span>
      <span id="meta-line"></span>
    </div>
    <h1 id="title"></h1>
    <div class="meta" id="stats"></div>
    <div class="toolbar">
      <input class="filter" id="q" placeholder="Filter turns, tool calls, files, or errors…" />
      <button class="btn primary" id="copy-handoff">Copy Cross-Agent Handoff</button>
      <button class="btn" id="toggle-handoff">Preview Handoff</button>
    </div>
    <div class="handoff-box" id="handoff-box"><pre id="handoff-pre"></pre></div>
  </header>
  <main id="turns"></main>
  <footer>Generated locally by <strong>session-loom</strong> — zero cloud upload, automatic secret redaction.</footer>
</div>
<script id="loom-data" type="application/json">{embedded_json}</script>
<script>
const data = JSON.parse(document.getElementById('loom-data').textContent);
const s = data.session;
document.getElementById('agent-pill').textContent = s.agent;
document.getElementById('redact-pill').textContent = data.redactions > 0 ? data.redactions + ' secrets redacted' : 'secret-checked';
document.getElementById('meta-line').textContent = [s.project, s.model, s.updated_at].filter(Boolean).join(' · ');
document.getElementById('title').textContent = s.title || s.id;
document.getElementById('handoff-pre').textContent = data.handoff;

const fmtNum = n => n >= 1e6 ? (n/1e6).toFixed(2)+'M' : n >= 1e3 ? (n/1e3).toFixed(1)+'K' : String(n||0);
const stats = [
  ['Turns', s.turn_count],
  ['Tool Calls', s.tool_call_count],
  ['Total Tokens', fmtNum(s.usage.total_tokens)],
  ['Cache Hit', Math.round((s.usage.cache_hit_ratio||0)*100)+'%'],
  ['Est. API Cost', '$'+(s.estimated_cost_usd||0).toFixed(3)],
];
document.getElementById('stats').innerHTML = stats.map(([k,v]) =>
  `<div class="stat"><div class="k">${{k}}</div><div class="v">${{v}}</div></div>`
).join('');

const esc = x => String(x||'').replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));
function renderTurns(q) {{
  const low = (q||'').trim().toLowerCase();
  const root = document.getElementById('turns');
  const htmlParts = [];
  for (const t of s.turns) {{
    const blob = [t.text, t.thinking, ...(t.tool_calls||[]).map(c => c.name+' '+c.arguments_preview+' '+c.output_preview)].join(' ').toLowerCase();
    if (low && !blob.includes(low)) continue;
    const toolsHtml = (t.tool_calls||[]).map(tc => `
      <div class="tc ${{tc.is_error ? 'err' : ''}}">
        <div class="tc-head">
          <span class="tc-name">${{esc(tc.name)}}</span>
          <span class="tc-arg">${{esc(tc.arguments_preview)}}</span>
          ${{tc.is_error ? '<span style="color:#f87171;font-weight:700">ERR</span>' : ''}}
        </div>
        ${{tc.output_preview ? `<div class="tc-out">${{esc(tc.output_preview)}}</div>` : ''}}
      </div>`).join('');
    const thinkHtml = t.thinking ? `<details class="thinking"><summary>Reasoning / Thinking</summary><pre class="body" style="margin-top:6px;color:#939bb0">${{esc(t.thinking)}}</pre></details>` : '';
    const tok = t.usage && t.usage.total_tokens ? `${{fmtNum(t.usage.total_tokens)}} tok` : '';
    htmlParts.push(`
      <article class="turn ${{esc(t.role)}}">
        <div class="turn-head">
          <span class="role">#${{t.index+1}} · ${{esc(t.role)}}</span>
          <span>${{[t.model, tok, t.timestamp].filter(Boolean).map(esc).join(' · ')}}</span>
        </div>
        ${{t.text ? `<pre class="body">${{esc(t.text)}}</pre>` : ''}}
        ${{thinkHtml}}
        ${{toolsHtml ? `<div class="tools">${{toolsHtml}}</div>` : ''}}
      </article>`);
  }}
  root.innerHTML = htmlParts.join('') || '<p style="color:#939bb0">No matching turns.</p>';
}}
renderTurns('');
document.getElementById('q').addEventListener('input', e => renderTurns(e.target.value));
document.getElementById('toggle-handoff').addEventListener('click', () => {{
  document.getElementById('handoff-box').classList.toggle('open');
}});
document.getElementById('copy-handoff').addEventListener('click', async e => {{
  await navigator.clipboard.writeText(data.handoff);
  e.target.textContent = 'Copied Handoff ✓';
  setTimeout(() => e.target.textContent = 'Copy Cross-Agent Handoff', 1800);
}});
</script>
</body>
</html>
"""
