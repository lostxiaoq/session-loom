"""Cross-agent token, cache efficiency, project hotspot, and activity analytics."""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
from collections import Counter
from typing import Any

from .diagnostics import diagnose_session
from .models import TokenUsage
from .pricing import estimate_cache_savings_usd
from .redactor import redact_str
from .store import SessionStore, _parse_since_cutoff


def compute_analytics(
    store: SessionStore,
    *,
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
) -> dict[str, Any]:
    """Compute cross-agent analytics across indexed sessions (optionally filtered by agent/project/since)."""
    clauses: list[str] = []
    params: list[Any] = []
    if agent:
        clauses.append("agent = ?")
        params.append(agent)
    if project:
        clauses.append("project = ?")
        params.append(project)
    cutoff = _parse_since_cutoff(since)
    if cutoff:
        clauses.append("updated_at >= ?")
        params.append(cutoff)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = store._conn.execute(f"SELECT * FROM sessions {where}", params).fetchall()

    total_usage = TokenUsage()
    total_cost = 0.0
    total_cache_savings = 0.0
    total_turns = 0
    total_tools = 0
    total_errors = 0

    by_agent: dict[str, dict[str, Any]] = {}
    by_project: dict[str, dict[str, Any]] = {}
    by_model: dict[str, dict[str, Any]] = {}
    by_day: dict[str, dict[str, Any]] = {}
    file_edits: Counter[str] = Counter()

    for r in rows:
        u = TokenUsage(
            input_tokens=r["input_tokens"],
            output_tokens=r["output_tokens"],
            cache_read_tokens=r["cache_read_tokens"],
            cache_write_tokens=r["cache_write_tokens"],
            reasoning_tokens=r["reasoning_tokens"],
        )
        mdl = r["model"] or "(unknown)"
        cost = float(r["estimated_cost_usd"] or 0.0)
        cache_savings = estimate_cache_savings_usd(mdl, u)
        total_usage.add(u)
        total_cost += cost
        total_cache_savings += cache_savings
        total_turns += int(r["turn_count"])
        total_tools += int(r["tool_call_count"])
        total_errors += int(r["error_count"])

        # By agent
        ag = r["agent"]
        ag_slot = by_agent.setdefault(
            ag,
            {
                "agent": ag,
                "sessions": 0,
                "turns": 0,
                "tool_calls": 0,
                "total_tokens": 0,
                "cache_read_tokens": 0,
                "estimated_cost_usd": 0.0,
                "cache_savings_usd": 0.0,
            },
        )
        ag_slot["sessions"] += 1
        ag_slot["turns"] += int(r["turn_count"])
        ag_slot["tool_calls"] += int(r["tool_call_count"])
        ag_slot["total_tokens"] += u.total_tokens
        ag_slot["cache_read_tokens"] += u.cache_read_tokens
        ag_slot["estimated_cost_usd"] = round(ag_slot["estimated_cost_usd"] + cost, 4)
        ag_slot["cache_savings_usd"] = round(ag_slot["cache_savings_usd"] + cache_savings, 4)

        # By project
        proj = r["project"] or "(unknown)"
        p_slot = by_project.setdefault(
            proj,
            {
                "project": proj,
                "sessions": 0,
                "agents": set(),
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
            },
        )
        p_slot["sessions"] += 1
        p_slot["agents"].add(ag)
        p_slot["total_tokens"] += u.total_tokens
        p_slot["estimated_cost_usd"] = round(p_slot["estimated_cost_usd"] + cost, 4)

        # By model
        m_slot = by_model.setdefault(
            mdl,
            {
                "model": mdl,
                "sessions": 0,
                "total_tokens": 0,
                "cache_read_tokens": 0,
                "estimated_cost_usd": 0.0,
                "cache_savings_usd": 0.0,
            },
        )
        m_slot["sessions"] += 1
        m_slot["total_tokens"] += u.total_tokens
        m_slot["cache_read_tokens"] += u.cache_read_tokens
        m_slot["estimated_cost_usd"] = round(m_slot["estimated_cost_usd"] + cost, 4)
        m_slot["cache_savings_usd"] = round(m_slot["cache_savings_usd"] + cache_savings, 4)

        # By day (YYYY-MM-DD)
        day = (r["updated_at"] or "")[:10]
        if len(day) == 10 and day[4] == "-":
            d_slot = by_day.setdefault(
                day,
                {
                    "day": day,
                    "sessions": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                    "cache_savings_usd": 0.0,
                },
            )
            d_slot["sessions"] += 1
            d_slot["total_tokens"] += u.total_tokens
            d_slot["estimated_cost_usd"] = round(d_slot["estimated_cost_usd"] + cost, 4)
            d_slot["cache_savings_usd"] = round(d_slot["cache_savings_usd"] + cache_savings, 4)

        for f in json.loads(r["files_edited_json"] or "[]"):
            if isinstance(f, str) and f:
                file_edits[f] += 1

    projects_list = [
        {**v, "agents": sorted(v["agents"])}
        for v in sorted(by_project.values(), key=lambda x: (-x["sessions"], -x["total_tokens"]))
    ][:15]
    models_list = sorted(
        by_model.values(), key=lambda x: (-x["estimated_cost_usd"], -x["sessions"])
    )[:12]
    agents_list = sorted(by_agent.values(), key=lambda x: (-x["sessions"], -x["total_tokens"]))
    days_list = sorted(by_day.values(), key=lambda x: x["day"])[-30:]
    heatmap_days = sorted(by_day.values(), key=lambda x: x["day"])[-140:]
    parsed_days: list[dt.date] = []
    for d_str in sorted(by_day.keys()):
        try:
            parsed_days.append(dt.date.fromisoformat(d_str))
        except ValueError:
            continue
    longest_streak = 0
    cur_streak = 0
    prev_d: dt.date | None = None
    for d_val in parsed_days:
        if prev_d is not None and (d_val - prev_d).days == 1:
            cur_streak += 1
        else:
            cur_streak = 1
        if cur_streak > longest_streak:
            longest_streak = cur_streak
        prev_d = d_val

    return {
        "total_sessions": len(rows),
        "total_turns": total_turns,
        "total_tool_calls": total_tools,
        "total_errors": total_errors,
        "usage": total_usage.to_dict(),
        "estimated_cost_usd": round(total_cost, 4),
        "cache_savings_usd": round(total_cache_savings, 4),
        "active_days": len(parsed_days),
        "longest_streak_days": longest_streak,
        "by_agent": agents_list,
        "by_project": projects_list,
        "by_model": models_list,
        "by_day": days_list,
        "heatmap_days": heatmap_days,
        "top_edited_files": [
            {"file": path, "sessions": cnt} for path, cnt in file_edits.most_common(12)
        ],
    }


def export_sessions_csv(
    store: SessionStore,
    *,
    agent: str | None = None,
    since: str | None = None,
) -> str:
    """Export an auto-redacted RFC 4180 CSV spend & telemetry ledger across indexed sessions."""
    clauses: list[str] = []
    params: list[Any] = []
    if agent:
        clauses.append("agent = ?")
        params.append(agent)
    cutoff = _parse_since_cutoff(since)
    if cutoff:
        clauses.append("updated_at >= ?")
        params.append(cutoff)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = store._conn.execute(
        f"SELECT * FROM sessions {where} ORDER BY updated_at DESC",
        tuple(params),
    ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "session_id",
            "updated_at",
            "agent",
            "model",
            "project",
            "title",
            "turns",
            "tool_calls",
            "errors",
            "input_tokens",
            "output_tokens",
            "cache_read_tokens",
            "cache_write_tokens",
            "total_tokens",
            "cache_hit_ratio",
            "estimated_cost_usd",
            "cache_savings_usd",
        ]
    )
    for r in rows:
        u = TokenUsage(
            input_tokens=int(r["input_tokens"] or 0),
            output_tokens=int(r["output_tokens"] or 0),
            cache_read_tokens=int(r["cache_read_tokens"] or 0),
            cache_write_tokens=int(r["cache_write_tokens"] or 0),
            reasoning_tokens=int(r["reasoning_tokens"] or 0),
        )
        mdl = str(r["model"] or "")
        saved = estimate_cache_savings_usd(mdl, u)
        writer.writerow(
            [
                str(r["id"]),
                str(r["updated_at"] or ""),
                str(r["agent"] or ""),
                mdl,
                redact_str(str(r["project"] or ""), anonymize_home=True),
                redact_str(str(r["title"] or ""), anonymize_home=True),
                int(r["turn_count"] or 0),
                int(r["tool_call_count"] or 0),
                int(r["error_count"] or 0),
                u.input_tokens,
                u.output_tokens,
                u.cache_read_tokens,
                u.cache_write_tokens,
                u.total_tokens,
                round(u.cache_hit_ratio, 4),
                round(float(r["estimated_cost_usd"] or 0.0), 6),
                round(saved, 6),
            ]
        )
    return buf.getvalue()


def compute_waste_leaderboard(
    store: SessionStore,
    *,
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
    limit: int = 8,
    scan_limit: int = 120,
) -> list[dict[str, Any]]:
    """Rank recent sessions by friction waste & cost so developers spot token burn fast."""
    clauses: list[str] = []
    params: list[Any] = []
    if agent:
        clauses.append("agent = ?")
        params.append(agent)
    if project:
        clauses.append("project = ?")
        params.append(project)
    cutoff = _parse_since_cutoff(since)
    if cutoff:
        clauses.append("updated_at >= ?")
        params.append(cutoff)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(scan_limit)
    rows = store._conn.execute(
        f"SELECT id FROM sessions {where} ORDER BY estimated_cost_usd DESC, error_count DESC LIMIT ?",
        tuple(params),
    ).fetchall()

    ranked: list[dict[str, Any]] = []
    for r in rows:
        sess = store.get_session(str(r["id"]))
        if sess is None:
            continue
        diag = diagnose_session(sess)
        findings = diag.get("findings") or []
        top_finding = findings[0]["title"] if findings else "Clean run"
        ranked.append(
            {
                "id": sess.id,
                "agent": sess.agent,
                "project": sess.project,
                "title": redact_str(sess.title),
                "grade": diag["grade"],
                "score": int(diag["score"]),
                "finding_count": len(findings),
                "top_finding": top_finding,
                "total_tokens": sess.usage.total_tokens,
                "cache_hit_ratio": round(sess.usage.cache_hit_ratio, 4),
                "estimated_cost_usd": round(sess.estimated_cost_usd, 4),
            }
        )

    # Prioritize sessions with actual friction findings, then lowest score, then highest cost
    ranked.sort(key=lambda x: (0 if x["finding_count"] > 0 else 1, x["score"], -x["estimated_cost_usd"]))
    return ranked[:limit]
