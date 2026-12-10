"""Deterministic Daily Standup & Weekly Engineering Digest (`session-loom digest`)."""

from __future__ import annotations

import datetime as dt
import json
from collections import Counter, defaultdict
from typing import Any

from .models import TokenUsage
from .redactor import redact_str
from .store import SessionStore


def build_digest(
    store: SessionStore,
    *,
    days: int = 1,
    project: str | None = None,
    today: dt.date | None = None,
) -> dict[str, Any]:
    """Summarize multi-agent engineering activity over the last N days, grouped by project."""
    rows = store._conn.execute(
        "SELECT id, agent, title, project, updated_at, turn_count, tool_call_count, error_count, "
        "input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, reasoning_tokens, "
        "estimated_cost_usd, files_edited_json FROM sessions ORDER BY updated_at DESC LIMIT 800"
    ).fetchall()

    # Anchor window on today (or latest indexed day if demo/synthetic data is in another date window)
    ref_day = today or dt.date.today()
    latest_day = ""
    for r in rows:
        d = (r["updated_at"] or "")[:10]
        if len(d) == 10 and d > latest_day:
            latest_day = d
    if latest_day and today is None:
        try:
            ld = dt.date.fromisoformat(latest_day)
            if ld > ref_day:
                ref_day = ld
        except ValueError:
            pass

    window_days = max(1, int(days))
    cutoff = (ref_day - dt.timedelta(days=window_days - 1)).isoformat()
    proj_filter = (project or "").strip().lower()

    total_usage = TokenUsage()
    total_cost = 0.0
    total_sessions = 0
    agent_counts: Counter[str] = Counter()
    by_project: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"project": "", "sessions": [], "files_edited": Counter(), "agents": set(), "blockers": []}
    )

    for r in rows:
        day_str = (r["updated_at"] or "")[:10]
        if day_str and day_str < cutoff:
            continue
        proj = str(r["project"] or "(general)")
        if proj_filter and proj_filter not in proj.lower():
            continue

        total_sessions += 1
        agent = str(r["agent"])
        agent_counts[agent] += 1
        total_cost += float(r["estimated_cost_usd"] or 0.0)
        total_usage.add(
            TokenUsage(
                input_tokens=int(r["input_tokens"] or 0),
                output_tokens=int(r["output_tokens"] or 0),
                cache_read_tokens=int(r["cache_read_tokens"] or 0),
                cache_write_tokens=int(r["cache_write_tokens"] or 0),
                reasoning_tokens=int(r["reasoning_tokens"] or 0),
            )
        )

        slot = by_project[proj]
        slot["project"] = proj
        slot["agents"].add(agent)
        edited = json.loads(r["files_edited_json"] or "[]")
        for f in edited:
            if isinstance(f, str) and f.strip():
                slot["files_edited"][redact_str(f.strip())] += 1

        # Inspect last shell error (unresolved blocker hint)
        blocker = ""
        if int(r["error_count"] or 0) > 0:
            full = store.get_session(str(r["id"]))
            if full is not None:
                shell_calls = [tc for t in full.turns for tc in t.tool_calls if tc.kind == "shell"]
                if shell_calls and shell_calls[-1].is_error and shell_calls[-1].command:
                    blocker = redact_str(shell_calls[-1].command.splitlines()[0])[:90]
                    slot["blockers"].append(f"[{agent}] `{blocker}`")

        slot["sessions"].append(
            {
                "id": str(r["id"]),
                "agent": agent,
                "title": redact_str(str(r["title"] or "")),
                "day": day_str,
                "turns": int(r["turn_count"] or 0),
                "errors": int(r["error_count"] or 0),
                "unresolved_blocker": blocker,
            }
        )

    projects_out = []
    for slot in sorted(by_project.values(), key=lambda x: -len(x["sessions"])):
        projects_out.append(
            {
                "project": slot["project"],
                "agents": sorted(slot["agents"]),
                "session_count": len(slot["sessions"]),
                "sessions": slot["sessions"][:8],
                "top_files": [f for f, _ in slot["files_edited"].most_common(6)],
                "blockers": slot["blockers"][:4],
            }
        )

    return {
        "window_days": window_days,
        "since": cutoff,
        "until": ref_day.isoformat(),
        "total_sessions": total_sessions,
        "agents": dict(agent_counts),
        "total_tokens": total_usage.total_tokens,
        "cache_hit_ratio": round(total_usage.cache_hit_ratio, 4),
        "estimated_cost_usd": round(total_cost, 2),
        "projects": projects_out,
    }


def format_digest(digest: dict[str, Any], *, fmt: str = "markdown") -> str:
    """Format a digest payload for Markdown standup notes or Slack paste."""
    if fmt == "json":
        return json.dumps(digest, indent=2, ensure_ascii=False)

    win = digest["window_days"]
    label = "Daily Standup Digest (24h)" if win == 1 else f"Engineering Digest (Last {win} Days)"
    cache_pct = round(float(digest["cache_hit_ratio"]) * 100)
    toks = int(digest["total_tokens"])
    if toks >= 1_000_000_000:
        tok_str = f"{toks / 1_000_000_000:.2f}B"
    elif toks >= 1_000_000:
        tok_str = f"{toks / 1_000_000:.1f}M"
    elif toks >= 1_000:
        tok_str = f"{toks / 1_000:.1f}K"
    else:
        tok_str = str(toks)

    is_slack = fmt == "slack"
    b = "*" if is_slack else "**"
    h1 = f"*{label}* ({digest['since']} → {digest['until']})" if is_slack else f"# {label} ({digest['since']} → {digest['until']})"

    lines = [
        h1,
        "",
        f"{b}Summary:{b} {digest['total_sessions']} session(s) · {tok_str} tokens · {cache_pct}% cache hit · est. ${digest['estimated_cost_usd']:.2f}",
    ]
    if digest["agents"]:
        ag_str = ", ".join(f"{k} ({v})" for k, v in sorted(digest["agents"].items(), key=lambda kv: -kv[1]))
        lines.append(f"{b}Agents:{b} {ag_str}")

    if not digest["projects"]:
        lines.extend(["", "_No coding sessions recorded in this time window._"])
        return "\n".join(lines)

    for p in digest["projects"]:
        lines.append("")
        p_head = f"*{p['project']}* ({p['session_count']} sess)" if is_slack else f"## {p['project']} ({p['session_count']} sessions)"
        lines.append(p_head)
        for s in p["sessions"]:
            lines.append(f"- [{s['agent']}] {s['title']}")
        if p["top_files"]:
            files_joined = ", ".join(f"`{f}`" for f in p["top_files"][:5])
            lines.append(f"  - Key files: {files_joined}")
        if p["blockers"]:
            lines.append(f"  - Open blockers: {'; '.join(p['blockers'])}")

    return "\n".join(lines)
