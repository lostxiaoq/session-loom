"""Cross-session file blame ("Why did this file change?") & AGENTS.md memory distiller."""

from __future__ import annotations

import json
import os
from collections import Counter
from typing import Any

from .redactor import redact_str
from .store import SessionStore


def blame_file(
    store: SessionStore,
    file_query: str,
    *,
    limit: int = 25,
) -> dict[str, Any]:
    """Find every session across all coding agents that edited or read a matching file path."""
    needle = (file_query or "").strip().lower()
    if not needle:
        return {"query": file_query, "matches": []}

    rows = store._conn.execute(
        "SELECT id, agent, title, project, model, updated_at, files_edited_json, files_read_json, turn_count, error_count "
        "FROM sessions ORDER BY updated_at DESC"
    ).fetchall()

    matches: list[dict[str, Any]] = []
    for r in rows:
        edited = [str(p) for p in json.loads(r["files_edited_json"] or "[]")]
        read = [str(p) for p in json.loads(r["files_read_json"] or "[]")]

        matched_edited = [p for p in edited if needle in p.lower()]
        matched_read = [p for p in read if needle in p.lower() and p not in matched_edited]
        if not matched_edited and not matched_read:
            continue

        # Pull the first user prompt and final assistant conclusion to answer "WHY"
        first_user = store._conn.execute(
            "SELECT text FROM turns WHERE session_id = ? AND role = 'user' AND text != '' ORDER BY turn_index ASC LIMIT 1",
            (r["id"],),
        ).fetchone()
        last_asst = store._conn.execute(
            "SELECT text FROM turns WHERE session_id = ? AND role = 'assistant' AND text != '' ORDER BY turn_index DESC LIMIT 1",
            (r["id"],),
        ).fetchone()

        matches.append(
            {
                "session_id": r["id"],
                "agent": r["agent"],
                "title": redact_str(r["title"]),
                "project": r["project"],
                "model": r["model"],
                "updated_at": r["updated_at"],
                "action": "edited" if matched_edited else "read",
                "matched_paths": [redact_str(p) for p in (matched_edited or matched_read)[:5]],
                "turn_count": int(r["turn_count"]),
                "error_count": int(r["error_count"]),
                "why_prompt": redact_str((first_user["text"] if first_user else "")[:280]),
                "outcome": redact_str((last_asst["text"] if last_asst else "")[:320]),
            }
        )
        if len(matches) >= limit:
            break

    return {
        "query": file_query,
        "total_matches": len(matches),
        "matches": matches,
    }


def distill_project_memory(
    store: SessionStore,
    project: str,
    *,
    max_sessions: int = 40,
    fmt: str = "markdown",
) -> str:
    """Deterministically distill recurring commands, hotspot files, and pitfalls into AGENTS.md."""
    summaries = store.list_sessions(project=project, limit=max_sessions)
    if not summaries:
        if fmt == "json":
            return json.dumps({"project": project, "sessions_analyzed": 0}, indent=2)
        return f"# Project Memory — {project}\n\nNo indexed sessions matched project `{project}`."

    agents_used: Counter[str] = Counter()
    edited_files: Counter[str] = Counter()
    ok_commands: Counter[str] = Counter()
    failed_commands: Counter[str] = Counter()
    recent_decisions: list[dict[str, str]] = []

    for item in summaries:
        agents_used[item["agent"]] += 1
        sess = store.get_session(item["id"])
        if sess is None:
            continue
        for f in sess.files_edited:
            short = _short_path(f, sess.cwd)
            edited_files[short] += 1
        for t in sess.turns:
            for tc in t.tool_calls:
                if tc.command:
                    cmd_line = redact_str(tc.command.splitlines()[0].strip())[:110]
                    if not cmd_line:
                        continue
                    if tc.is_error:
                        failed_commands[cmd_line] += 1
                    else:
                        ok_commands[cmd_line] += 1
        # Collect recent completed session summaries as decision log entries
        if len(recent_decisions) < 8:
            last_asst = next(
                (redact_str(t.text).strip() for t in reversed(sess.turns) if t.role == "assistant" and t.text.strip()),
                "",
            )
            recent_decisions.append(
                {
                    "date": (sess.updated_at or "")[:10],
                    "agent": sess.agent,
                    "title": redact_str(sess.title),
                    "summary": (last_asst.splitlines()[0][:180] if last_asst else ""),
                }
            )

    structured = {
        "project": project,
        "sessions_analyzed": len(summaries),
        "agents": dict(agents_used.most_common()),
        "hotspot_files": [{"file": f, "sessions": c} for f, c in edited_files.most_common(12)],
        "verified_commands": [{"command": c, "runs": n} for c, n in ok_commands.most_common(10)],
        "recurring_pitfalls": [{"command": c, "failures": n} for c, n in failed_commands.most_common(8)],
        "recent_work_log": recent_decisions,
    }
    if fmt == "json":
        return json.dumps(structured, indent=2, ensure_ascii=False)

    agents_str = ", ".join(f"{ag} ({n})" for ag, n in agents_used.most_common())
    lines = [
        f"# Distilled Project Memory (`AGENTS.md`) — {project}",
        "",
        f"> Generated deterministically by **session-loom** from **{len(summaries)}** local coding sessions across: {agents_str}.",
        "",
    ]

    if structured["hotspot_files"]:
        lines.append("## Core Architecture Hotspots (Most Frequently Edited)")
        for item in structured["hotspot_files"][:10]:
            lines.append(f"- `{item['file']}` *(edited across {item['sessions']} session{'s' if item['sessions'] > 1 else ''})*")
        lines.append("")

    if structured["verified_commands"]:
        lines.append("## Verified Build / Test / Dev Commands")
        for item in structured["verified_commands"][:8]:
            lines.append(f"- `{item['command']}` *(run {item['runs']}×)*")
        lines.append("")

    if structured["recurring_pitfalls"]:
        lines.append("## Known Pitfalls & Commands That Failed Recently")
        for item in structured["recurring_pitfalls"][:6]:
            lines.append(f"- ⚠️ `{item['command']}` *(failed {item['failures']}× — verify prerequisites before retrying)*")
        lines.append("")

    if recent_decisions:
        lines.append("## Recent Multi-Agent Engineering Log")
        for d in recent_decisions:
            summary_tail = f" — {d['summary']}" if d["summary"] else ""
            lines.append(f"- **[{d['date']} · {d['agent']}]** {d['title']}{summary_tail}")
        lines.append("")

    lines.append("---")
    lines.append("*Auto-redacted local memory distilled without external LLM calls.*")
    return "\n".join(lines)


def _short_path(path: str, cwd: str) -> str:
    clean = redact_str(path, anonymize_home=True)
    if cwd:
        clean_cwd = redact_str(cwd, anonymize_home=True).rstrip("/")
        if clean.startswith(clean_cwd + "/"):
            return clean[len(clean_cwd) + 1 :]
    parts = [p for p in clean.split("/") if p]
    if len(parts) > 3:
        return os.path.join(*parts[-3:])
    return clean
