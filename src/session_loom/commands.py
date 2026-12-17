"""Deterministic Cross-Agent Shell Command Explorer (`session-loom commands`).

Indexes, deduplicates, and auto-redacts shell commands executed across all 16 AI
coding agents so developers (and agents via MCP) can rediscover working build,
test, and debugging commands or audit recurring command failures — 100% locally.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .redactor import redact_str
from .store import SessionStore, _parse_since_cutoff

_WS_RE = re.compile(r"\s+")


def _normalize_command(raw: str) -> str:
    return _WS_RE.sub(" ", (raw or "").strip())


def _truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def extract_commands(
    store: SessionStore,
    *,
    query: str | None = None,
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
    status: str | None = None,
    limit: int = 40,
) -> dict[str, Any]:
    """Extract, deduplicate, and rank auto-redacted shell commands across sessions."""
    clauses = [
        "t.tool_calls_json != '[]'",
        """(t.tool_calls_json LIKE '%"shell"%' OR t.tool_calls_json LIKE '%"command": "%')""",
    ]
    params: list[Any] = []
    if agent:
        clauses.append("s.agent = ?")
        params.append(agent)
    if project:
        clauses.append("LOWER(s.project) LIKE ?")
        params.append(f"%{project.lower()}%")
    cutoff = _parse_since_cutoff(since)
    if cutoff:
        clauses.append("s.updated_at >= ?")
        params.append(cutoff)

    sql = f"""
        SELECT
            s.id AS session_id,
            s.agent,
            s.project,
            s.title,
            s.updated_at,
            t.turn_index,
            t.timestamp,
            t.tool_calls_json
        FROM turns t
        JOIN sessions s ON s.id = t.session_id
        WHERE {' AND '.join(clauses)}
        ORDER BY s.updated_at DESC, t.turn_index DESC
    """
    rows = store._conn.execute(sql, tuple(params)).fetchall()

    q_low = (query or "").strip().lower()
    status_norm = (status or "").strip().lower()
    if status_norm not in {"", "all", "failed", "succeeded"}:
        status_norm = ""

    grouped: dict[str, dict[str, Any]] = {}
    total_executions = 0
    failed_executions = 0

    for row in rows:
        try:
            calls = json.loads(row["tool_calls_json"] or "[]")
        except json.JSONDecodeError:
            continue
        if not isinstance(calls, list):
            continue

        sess_id = str(row["session_id"])
        sess_agent = str(row["agent"])
        sess_project = str(row["project"] or "(unknown)")
        sess_title = str(row["title"] or "")
        turn_idx = int(row["turn_index"])
        ts = str(row["timestamp"] or row["updated_at"] or "")

        for tc in calls:
            if not isinstance(tc, dict):
                continue
            kind = str(tc.get("kind") or "")
            raw_cmd = str(tc.get("command") or "").strip()
            if not raw_cmd and kind == "shell":
                raw_cmd = str(tc.get("arguments_preview") or "").strip()
            if not raw_cmd:
                continue

            redacted_cmd = redact_str(raw_cmd, anonymize_home=True).strip()
            if not redacted_cmd:
                continue
            norm_key = _normalize_command(redacted_cmd)
            if not norm_key:
                continue

            if q_low and (
                q_low not in norm_key.lower()
                and q_low not in sess_project.lower()
                and q_low not in sess_agent.lower()
                and q_low not in sess_title.lower()
            ):
                continue

            is_err = bool(tc.get("is_error"))
            total_executions += 1
            if is_err:
                failed_executions += 1

            slot = grouped.get(norm_key)
            if slot is None:
                err_prev = ""
                if is_err:
                    err_prev = _truncate(
                        _normalize_command(redact_str(str(tc.get("output_preview") or ""), anonymize_home=True)),
                        160,
                    )
                grouped[norm_key] = {
                    "command": _truncate(norm_key, 360),
                    "runs": 1,
                    "ok_runs": 0 if is_err else 1,
                    "error_runs": 1 if is_err else 0,
                    "agents": {sess_agent},
                    "projects": {sess_project} if sess_project else set(),
                    "last_seen": ts,
                    "last_session_id": sess_id,
                    "last_turn_index": turn_idx,
                    "last_error_preview": err_prev,
                }
            else:
                slot["runs"] += 1
                if is_err:
                    slot["error_runs"] += 1
                    if not slot["last_error_preview"] and tc.get("output_preview"):
                        slot["last_error_preview"] = _truncate(
                            _normalize_command(redact_str(str(tc.get("output_preview") or ""), anonymize_home=True)),
                            160,
                        )
                else:
                    slot["ok_runs"] += 1
                slot["agents"].add(sess_agent)
                if sess_project:
                    slot["projects"].add(sess_project)
                if ts > slot["last_seen"]:
                    slot["last_seen"] = ts
                    slot["last_session_id"] = sess_id
                    slot["last_turn_index"] = turn_idx

    items: list[dict[str, Any]] = []
    for slot in grouped.values():
        if status_norm == "failed" and slot["error_runs"] <= 0:
            continue
        if status_norm == "succeeded" and slot["ok_runs"] <= 0:
            continue
        runs = int(slot["runs"])
        ok_runs = int(slot["ok_runs"])
        items.append(
            {
                "command": slot["command"],
                "runs": runs,
                "ok_runs": ok_runs,
                "error_runs": int(slot["error_runs"]),
                "success_rate": round(ok_runs / runs, 4) if runs else 0.0,
                "agents": sorted(slot["agents"]),
                "projects": sorted(slot["projects"]),
                "last_seen": slot["last_seen"],
                "last_session_id": slot["last_session_id"],
                "last_turn_index": slot["last_turn_index"],
                "last_error_preview": slot["last_error_preview"],
            }
        )

    if status_norm == "failed":
        items.sort(key=lambda x: (x["error_runs"], x["runs"], x["last_seen"]), reverse=True)
    else:
        items.sort(key=lambda x: (x["runs"], x["ok_runs"], x["last_seen"]), reverse=True)

    capped = items[: max(1, limit)]
    return {
        "total_executions": total_executions,
        "unique_commands": len(items),
        "failed_executions": failed_executions,
        "commands": capped,
    }


def format_commands_markdown(report: dict[str, Any]) -> str:
    """Format an extracted cross-agent shell command library as Markdown."""
    commands = report.get("commands") or []
    lines = [
        "# Cross-Agent Shell Command History (Auto-Redacted)",
        "",
        f"- **Total executions**: {report.get('total_executions', 0)} "
        f"| **Unique commands**: {report.get('unique_commands', 0)} "
        f"| **Failed runs**: {report.get('failed_executions', 0)}",
        "",
    ]
    if not commands:
        lines.append("_No matching shell commands found._")
        return "\n".join(lines) + "\n"

    for i, item in enumerate(commands, 1):
        agents = ", ".join(item.get("agents") or [])
        projects = ", ".join((item.get("projects") or [])[:3])
        rate = int(round(float(item.get("success_rate") or 0.0) * 100))
        lines.append(
            f"## {i}. ×{item['runs']} ({rate}% ok · {item['error_runs']} err) · `{agents}` · `{projects}`"
        )
        lines.append("")
        lines.append("```bash")
        lines.append(item["command"])
        lines.append("```")
        if item.get("last_error_preview"):
            lines.append(f"- Last error: `{item['last_error_preview']}`")
        lines.append("")
    return "\n".join(lines)
