"""Cross-Agent Tool & MCP Server Reliability Telemetry (`session-loom tools`).

Aggregates tool call volumes, category mix (`read`/`write`/`shell`/`search`/`web`/`other`),
per-MCP-server rollups, and error rates across all 16 coding agents — 100% locally.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .redactor import redact_str
from .store import SessionStore, _parse_since_cutoff

_MCP_DUNDER_RE = re.compile(r"^mcp__([a-zA-Z0-9_-]+)__")
_MCP_SINGLE_RE = re.compile(r"^mcp_([a-zA-Z0-9-]+)_([a-zA-Z0-9_-]+)$")
_WS_RE = re.compile(r"\s+")


def extract_mcp_server(tool_name: str) -> str | None:
    """Extract the MCP server prefix from standard MCP tool names, if present."""
    name = (tool_name or "").strip()
    if not name:
        return None
    m = _MCP_DUNDER_RE.match(name)
    if m:
        return m.group(1)
    m2 = _MCP_SINGLE_RE.match(name)
    if m2:
        return m2.group(1)
    return None


def _short_preview(raw: str, max_len: int = 140) -> str:
    clean = _WS_RE.sub(" ", redact_str((raw or "").strip(), anonymize_home=True))
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 1].rstrip() + "…"


def compute_tool_telemetry(
    store: SessionStore,
    *,
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
    failed_only: bool = False,
    limit: int = 30,
) -> dict[str, Any]:
    """Compute cross-agent tool usage, category mix, MCP server stats, and failure rates."""
    clauses = ["t.tool_calls_json != '[]'"]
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

    total_calls = 0
    total_errors = 0
    by_kind: dict[str, dict[str, Any]] = {}
    by_mcp: dict[str, dict[str, Any]] = {}
    by_tool: dict[str, dict[str, Any]] = {}

    for row in rows:
        try:
            calls = json.loads(row["tool_calls_json"] or "[]")
        except json.JSONDecodeError:
            continue
        if not isinstance(calls, list):
            continue

        sess_id = str(row["session_id"])
        sess_agent = str(row["agent"])
        turn_idx = int(row["turn_index"])

        for tc in calls:
            if not isinstance(tc, dict):
                continue
            name = str(tc.get("name") or "").strip() or "unknown"
            kind = str(tc.get("kind") or "other").strip() or "other"
            is_err = bool(tc.get("is_error"))
            mcp_srv = extract_mcp_server(name)

            total_calls += 1
            if is_err:
                total_errors += 1

            k_slot = by_kind.setdefault(kind, {"kind": kind, "calls": 0, "errors": 0})
            k_slot["calls"] += 1
            if is_err:
                k_slot["errors"] += 1

            if mcp_srv:
                m_slot = by_mcp.setdefault(
                    mcp_srv, {"server": mcp_srv, "calls": 0, "errors": 0, "tools": set()}
                )
                m_slot["calls"] += 1
                m_slot["tools"].add(name)
                if is_err:
                    m_slot["errors"] += 1

            t_slot = by_tool.get(name)
            if t_slot is None:
                t_slot = {
                    "name": name,
                    "kind": kind,
                    "mcp_server": mcp_srv,
                    "calls": 0,
                    "errors": 0,
                    "agents": set(),
                    "last_error_session_id": "",
                    "last_error_turn_index": None,
                    "last_error_preview": "",
                }
                by_tool[name] = t_slot
            t_slot["calls"] += 1
            t_slot["agents"].add(sess_agent)
            if is_err:
                t_slot["errors"] += 1
                if not t_slot["last_error_session_id"]:
                    t_slot["last_error_session_id"] = sess_id
                    t_slot["last_error_turn_index"] = turn_idx
                    t_slot["last_error_preview"] = _short_preview(str(tc.get("output_preview") or ""))

    kinds_list = [
        {
            "kind": k["kind"],
            "calls": k["calls"],
            "errors": k["errors"],
            "share": round(k["calls"] / total_calls, 4) if total_calls else 0.0,
            "error_rate": round(k["errors"] / k["calls"], 4) if k["calls"] else 0.0,
        }
        for k in sorted(by_kind.values(), key=lambda x: (-x["calls"], x["kind"]))
    ]

    mcp_list = [
        {
            "server": m["server"],
            "calls": m["calls"],
            "errors": m["errors"],
            "tool_count": len(m["tools"]),
            "error_rate": round(m["errors"] / m["calls"], 4) if m["calls"] else 0.0,
        }
        for m in sorted(by_mcp.values(), key=lambda x: (-x["calls"], x["server"]))
    ]

    tools_list: list[dict[str, Any]] = []
    for t in by_tool.values():
        if failed_only and t["errors"] <= 0:
            continue
        calls_n = int(t["calls"])
        errs_n = int(t["errors"])
        tools_list.append(
            {
                "name": t["name"],
                "kind": t["kind"],
                "mcp_server": t["mcp_server"],
                "calls": calls_n,
                "errors": errs_n,
                "error_rate": round(errs_n / calls_n, 4) if calls_n else 0.0,
                "agents": sorted(t["agents"]),
                "last_error_session_id": t["last_error_session_id"],
                "last_error_turn_index": t["last_error_turn_index"],
                "last_error_preview": t["last_error_preview"],
            }
        )

    if failed_only:
        tools_list.sort(key=lambda x: (-x["errors"], -x["error_rate"], -x["calls"], x["name"]))
    else:
        tools_list.sort(key=lambda x: (-x["calls"], -x["errors"], x["name"]))

    return {
        "total_calls": total_calls,
        "total_errors": total_errors,
        "error_rate": round(total_errors / total_calls, 4) if total_calls else 0.0,
        "unique_tools": len(by_tool),
        "by_kind": kinds_list,
        "by_mcp_server": mcp_list[:15],
        "tools": tools_list[: max(1, limit)],
    }


def format_tool_telemetry_text(report: dict[str, Any]) -> str:
    """Format cross-agent tool & MCP reliability telemetry for terminal display."""
    total = int(report.get("total_calls") or 0)
    errs = int(report.get("total_errors") or 0)
    rate = float(report.get("error_rate") or 0.0) * 100
    lines = [
        f"Tool Calls: {total:,}  Unique Tools: {report.get('unique_tools', 0)}  "
        f"Errors: {errs:,} ({rate:.1f}% fail rate)",
    ]
    by_kind = report.get("by_kind") or []
    if by_kind:
        lines.append("\nBy Category:")
        for k in by_kind:
            lines.append(
                f"  {k['kind']:<10s}  {k['calls']:>6,d} calls ({k['share']*100:5.1f}%)  "
                f"{k['errors']:>4,d} err ({k['error_rate']*100:4.1f}%)"
            )
    by_mcp = report.get("by_mcp_server") or []
    if by_mcp:
        lines.append("\nBy MCP Server:")
        for m in by_mcp[:10]:
            lines.append(
                f"  {m['server']:<22s}  {m['calls']:>6,d} calls  {m['tool_count']:>2d} tools  "
                f"{m['errors']:>4,d} err ({m['error_rate']*100:4.1f}%)"
            )
    tools = report.get("tools") or []
    if tools:
        lines.append("\nTop Tools:")
        for t in tools:
            ags = ",".join((t.get("agents") or [])[:3])
            lines.append(
                f"  {t['name'][:30]:<30s} [{t['kind']:<6s}] {t['calls']:>6,d} calls  "
                f"{t['errors']:>4,d} err ({t['error_rate']*100:4.1f}%)  ({ags})"
            )
    return "\n".join(lines)
