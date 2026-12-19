"""Cross-Agent Project Portfolio Dashboard (`session-loom projects`).

Rolls up sessions, tokens, prompt-cache hit rate, estimated spend, cache savings,
errors, edited files, active agents, top model, and last-active date per project.
"""

from __future__ import annotations

import json
import unicodedata
from collections import Counter
from typing import Any

from .models import TokenUsage
from .pricing import estimate_cache_savings_usd
from .store import SessionStore, _parse_since_cutoff

PROJECT_SORT_CHOICES = ("cost", "tokens", "sessions", "recent", "errors", "savings")


def list_project_portfolio(
    store: SessionStore,
    *,
    sort_by: str = "cost",
    agent: str | None = None,
    since: str | None = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Aggregate multi-agent session telemetry grouped by project/repository."""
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
    rows = store._conn.execute(f"SELECT * FROM sessions {where}", tuple(params)).fetchall()

    by_proj: dict[str, dict[str, Any]] = {}
    for r in rows:
        proj = str(r["project"] or "(unknown)")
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

        slot = by_proj.get(proj)
        if slot is None:
            slot = {
                "project": proj,
                "sessions": 0,
                "turns": 0,
                "tool_calls": 0,
                "errors": 0,
                "usage": TokenUsage(),
                "estimated_cost_usd": 0.0,
                "cache_savings_usd": 0.0,
                "agents": set(),
                "models": Counter(),
                "files": set(),
                "last_active": "",
            }
            by_proj[proj] = slot

        slot["sessions"] += 1
        slot["turns"] += int(r["turn_count"] or 0)
        slot["tool_calls"] += int(r["tool_call_count"] or 0)
        slot["errors"] += int(r["error_count"] or 0)
        slot["usage"].add(u)
        slot["estimated_cost_usd"] += cost
        slot["cache_savings_usd"] += saved
        slot["agents"].add(str(r["agent"]))
        if mdl:
            slot["models"][mdl] += 1
        if upd > slot["last_active"]:
            slot["last_active"] = upd
        for f in json.loads(r["files_edited_json"] or "[]"):
            if isinstance(f, str) and f:
                slot["files"].add(f)

    items: list[dict[str, Any]] = []
    for slot in by_proj.values():
        u: TokenUsage = slot["usage"]
        top_model = slot["models"].most_common(1)[0][0] if slot["models"] else ""
        items.append(
            {
                "project": slot["project"],
                "sessions": slot["sessions"],
                "turns": slot["turns"],
                "tool_calls": slot["tool_calls"],
                "errors": slot["errors"],
                "total_tokens": u.total_tokens,
                "cache_hit_ratio": round(u.cache_hit_ratio, 4),
                "estimated_cost_usd": round(slot["estimated_cost_usd"], 4),
                "cache_savings_usd": round(slot["cache_savings_usd"], 4),
                "agents": sorted(slot["agents"]),
                "top_model": top_model,
                "files_edited_count": len(slot["files"]),
                "last_active": slot["last_active"],
            }
        )

    if sort_by == "tokens":
        items.sort(key=lambda x: (-x["total_tokens"], -x["estimated_cost_usd"], x["project"]))
    elif sort_by == "sessions":
        items.sort(key=lambda x: (-x["sessions"], -x["estimated_cost_usd"], x["project"]))
    elif sort_by == "recent":
        items.sort(key=lambda x: (x["last_active"], x["sessions"]), reverse=True)
    elif sort_by == "errors":
        items.sort(key=lambda x: (-x["errors"], -x["estimated_cost_usd"], x["project"]))
    elif sort_by == "savings":
        items.sort(key=lambda x: (-x["cache_savings_usd"], -x["total_tokens"], x["project"]))
    else:
        items.sort(key=lambda x: (-x["estimated_cost_usd"], -x["sessions"], x["project"]))

    return items[: max(1, limit)]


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


def format_projects_text(items: list[dict[str, Any]]) -> str:
    """Format cross-agent project portfolio as a crisp terminal table."""
    if not items:
        return "No projects match this filter."
    lines = [
        f"Projects: {len(items)}  (sorted by selected metric)",
        f"{'Project':<24s} {'Sess':>4s} {'Tokens':>8s} {'Cache':>5s} {'Spend':>8s} {'Saved':>8s} {'Err':>4s}  {'Last Active':<10s}  Agents",
        "-" * 96,
    ]
    for it in items:
        cache_pct = f"{int(round(it['cache_hit_ratio'] * 100)):>3d}%"
        day = (it["last_active"] or "")[:10] or "n/a"
        ags = ",".join(it["agents"][:4])
        proj_col = _pad_display(str(it["project"]), 24)
        lines.append(
            f"{proj_col} {it['sessions']:>4d} {_fmt_tok(it['total_tokens']):>8s} "
            f"{cache_pct:>5s} {_fmt_usd(it['estimated_cost_usd']):>8s} {_fmt_usd(it['cache_savings_usd']):>8s} "
            f"{it['errors']:>4d}  {day:<10s}  [{ags}]"
        )
    return "\n".join(lines)
