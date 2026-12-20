"""Git-log style chronological cross-agent work stream (`session-loom log` / `timeline`).

Groups indexed sessions across all 16 coding agents by day with per-day token,
spend, and prompt-cache savings headers, optional `--stat` edited-file listings,
`--oneline` compact output, and ANSI color auto-detection.
"""

from __future__ import annotations

import json
import unicodedata
from typing import Any

from .models import TokenUsage
from .pricing import estimate_cache_savings_usd
from .redactor import redact_text
from .store import SessionStore, _parse_since_cutoff


def _clean(text: str) -> str:
    return redact_text(text or "", anonymize_home=True).text


def _pad_display(text: str, width: int) -> str:
    out: list[str] = []
    used = 0
    for ch in text:
        w = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if used + w > width:
            break
        out.append(ch)
        used += w
    return "".join(out) + (" " * (width - used))


def _fmt_tok(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _fmt_usd(v: float) -> str:
    if v >= 1000:
        return f"${v:,.0f}"
    if v >= 10:
        return f"${v:.1f}"
    return f"${v:.2f}"


def build_timeline(
    store: SessionStore,
    *,
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
    pinned_only: bool = False,
    tag: str | None = None,
    errors_only: bool = False,
    limit: int = 60,
) -> dict[str, Any]:
    """Build a chronological, day-grouped cross-agent coding timeline."""
    clauses: list[str] = []
    params: list[Any] = []
    if agent:
        clauses.append("s.agent = ?")
        params.append(agent)
    if project:
        clauses.append("s.project = ?")
        params.append(project)
    cutoff = _parse_since_cutoff(since)
    if cutoff:
        clauses.append("s.updated_at >= ?")
        params.append(cutoff)
    if errors_only:
        clauses.append("s.error_count > 0")
    if pinned_only:
        clauses.append("COALESCE(a.pinned, 0) = 1")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    fetch_limit = max(limit * 4, 200) if tag else max(1, limit)
    rows = store._conn.execute(
        f"""
        SELECT s.*, COALESCE(a.pinned, 0) AS pinned,
               COALESCE(a.tags_json, '[]') AS tags_json,
               COALESCE(a.note, '') AS note
        FROM sessions s
        LEFT JOIN session_annotations a ON a.session_id = s.id
        {where}
        ORDER BY s.updated_at DESC
        LIMIT ?
        """,
        (*params, fetch_limit),
    ).fetchall()

    days_map: dict[str, dict[str, Any]] = {}
    total_sessions = 0
    total_tokens = 0
    total_cost = 0.0
    total_saved = 0.0

    for r in rows:
        tags = json.loads(r["tags_json"] or "[]")
        if tag and tag not in tags:
            continue
        if total_sessions >= limit:
            break

        u = TokenUsage(
            input_tokens=int(r["input_tokens"] or 0),
            output_tokens=int(r["output_tokens"] or 0),
            cache_read_tokens=int(r["cache_read_tokens"] or 0),
            cache_write_tokens=int(r["cache_write_tokens"] or 0),
            reasoning_tokens=int(r["reasoning_tokens"] or 0),
        )
        mdl = str(r["model"] or "")
        cost = float(r["estimated_cost_usd"] or 0.0)
        saved = estimate_cache_savings_usd(mdl, u)
        upd = str(r["updated_at"] or "")
        day = upd[:10] if len(upd) >= 10 else "undated"
        hhmm = upd[11:16] if len(upd) >= 16 else "--:--"
        sid = str(r["id"])
        short_id = sid.split(":", 1)[-1][:10]
        files_edited = [_clean(str(f)) for f in json.loads(r["files_edited_json"] or "[]") if f]

        entry = {
            "id": sid,
            "short_id": short_id,
            "updated_at": upd,
            "day": day,
            "time": hhmm,
            "agent": str(r["agent"]),
            "project": _clean(str(r["project"] or "(unknown)")),
            "model": mdl,
            "title": _clean(str(r["title"] or sid)),
            "turn_count": int(r["turn_count"] or 0),
            "tool_call_count": int(r["tool_call_count"] or 0),
            "error_count": int(r["error_count"] or 0),
            "total_tokens": u.total_tokens,
            "estimated_cost_usd": round(cost, 4),
            "cache_savings_usd": round(saved, 4),
            "files_edited": files_edited,
            "pinned": bool(r["pinned"]),
            "tags": tags,
            "note": _clean(str(r["note"] or "")),
        }

        bucket = days_map.get(day)
        if bucket is None:
            bucket = {
                "day": day,
                "sessions_count": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
                "cache_savings_usd": 0.0,
                "error_count": 0,
                "agents": set(),
                "sessions": [],
            }
            days_map[day] = bucket

        bucket["sessions_count"] += 1
        bucket["total_tokens"] += u.total_tokens
        bucket["estimated_cost_usd"] += cost
        bucket["cache_savings_usd"] += saved
        bucket["error_count"] += entry["error_count"]
        bucket["agents"].add(entry["agent"])
        bucket["sessions"].append(entry)

        total_sessions += 1
        total_tokens += u.total_tokens
        total_cost += cost
        total_saved += saved

    days_list: list[dict[str, Any]] = []
    for day_key in sorted(days_map.keys(), reverse=True):
        b = days_map[day_key]
        days_list.append(
            {
                "day": b["day"],
                "sessions_count": b["sessions_count"],
                "total_tokens": b["total_tokens"],
                "estimated_cost_usd": round(b["estimated_cost_usd"], 4),
                "cache_savings_usd": round(b["cache_savings_usd"], 4),
                "error_count": b["error_count"],
                "agents": sorted(b["agents"]),
                "sessions": b["sessions"],
            }
        )

    return {
        "total_sessions": total_sessions,
        "total_days": len(days_list),
        "total_tokens": total_tokens,
        "total_cost_usd": round(total_cost, 4),
        "total_cache_savings_usd": round(total_saved, 4),
        "days": days_list,
    }


def format_timeline_text(
    timeline: dict[str, Any],
    *,
    stat: bool = False,
    oneline: bool = False,
    color: bool = False,
) -> str:
    """Format the chronological work stream like `git log` / `git log --stat`."""
    days = timeline.get("days") or []
    if not days:
        return "No sessions match this filter."

    def c(code: str, s: str) -> str:
        return f"\x1b[{code}m{s}\x1b[0m" if color else s

    lines: list[str] = []
    if oneline:
        for d in days:
            for s in d["sessions"]:
                star = c("33", "★") if s["pinned"] else " "
                ag = c("1;36", _pad_display(f"[{s['agent']}]", 13))
                proj = _pad_display(s["project"], 16)
                err_n = s["error_count"]
                err = c("31", f" {err_n}err") if err_n else ""
                stamp = f"{s['day']} {s['time']}"
                lines.append(
                    f"{star} {c('2', stamp)}  {ag} {proj} "
                    f"{s['title'][:58]}  {c('2', _fmt_usd(s['estimated_cost_usd']))}{err}"
                )
        return "\n".join(lines)

    for idx, d in enumerate(days):
        if idx > 0:
            lines.append("")
        d_err = d["error_count"]
        d_sav = d["cache_savings_usd"]
        err_part = f" · {c('31', f'{d_err} err')}" if d_err else ""
        sav_part = f" · {c('32', f'saved {_fmt_usd(d_sav)}')}" if d_sav >= 0.005 else ""
        header = (
            f"=== {d['day']}  ({d['sessions_count']} sess · "
            f"{_fmt_tok(d['total_tokens'])} tok · {_fmt_usd(d['estimated_cost_usd'])}{sav_part}{err_part}) ==="
        )
        lines.append(c("1", header))

        for s in d["sessions"]:
            star = c("33", "★") if s["pinned"] else " "
            ag = c("1;36", _pad_display(f"[{s['agent']}]", 13))
            proj = c("35", _pad_display(s["project"], 16))
            tags_s = ("  " + c("34", " ".join(f"#{t}" for t in s["tags"]))) if s["tags"] else ""
            lines.append(f"{star} {c('2', s['time'])}  {ag} {proj} {c('1', s['title'][:72])}{tags_s}")
            s_err = s["error_count"]
            s_sav = s["cache_savings_usd"]
            err_s = f" · {c('31', f'{s_err} err')}" if s_err else ""
            sav_s = f" · {c('32', f'saved {_fmt_usd(s_sav)}')}" if s_sav >= 0.005 else ""
            lines.append(
                f"        {c('2', s['short_id'])} · {s['turn_count']}t · {s['tool_call_count']} tools · "
                f"{_fmt_tok(s['total_tokens'])} tok · {_fmt_usd(s['estimated_cost_usd'])}{sav_s}{err_s}"
            )
            if s["note"]:
                lines.append(f"        {c('33', 'note:')} {s['note'][:100]}")
            if stat and s["files_edited"]:
                for fpath in s["files_edited"][:6]:
                    lines.append(f"        {c('32', '+')} {fpath}")
                if len(s["files_edited"]) > 6:
                    more_n = len(s["files_edited"]) - 6
                    lines.append(f"        {c('2', f'... +{more_n} more files')}")
    return "\n".join(lines)
