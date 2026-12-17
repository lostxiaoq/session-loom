"""Zero-dependency terminal spend, token, cache & friction dashboard (`session-loom top`)."""

from __future__ import annotations

import os
import sys
from typing import Any

from .analytics import compute_analytics, compute_waste_leaderboard
from .store import SessionStore

_SPARK = "▁▂▃▄▅▆▇█"


def _fmt_tokens(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _fmt_cost(usd: float) -> str:
    if usd >= 100:
        return f"${usd:,.1f}"
    if usd >= 10:
        return f"${usd:.2f}"
    return f"${usd:.3f}"


def _bar(ratio: float, width: int = 20) -> str:
    clamped = max(0.0, min(1.0, ratio))
    filled = int(round(clamped * width))
    return "█" * filled + "░" * (width - filled)


def _sparkline(values: list[float]) -> str:
    if not values:
        return ""
    hi = max(values)
    if hi <= 0:
        return _SPARK[0] * len(values)
    chars: list[str] = []
    for v in values:
        idx = int(round((max(0.0, v) / hi) * (len(_SPARK) - 1)))
        chars.append(_SPARK[min(len(_SPARK) - 1, max(0, idx))])
    return "".join(chars)


def should_use_color(no_color: bool = False) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    return bool(getattr(sys.stdout, "isatty", lambda: False)())


def build_top_snapshot(
    store: SessionStore,
    *,
    agent: str | None = None,
    since: str | None = None,
    budget_usd: float | None = None,
    limit: int = 6,
) -> dict[str, Any]:
    """Assemble analytics, friction watchlist, budget status, and annotation totals for `session-loom top`."""
    stats = compute_analytics(store, agent=agent, since=since)
    waste = compute_waste_leaderboard(store, agent=agent, since=since, limit=limit)
    pinned_count = int(
        store._conn.execute("SELECT COUNT(*) FROM session_annotations WHERE pinned = 1").fetchone()[0]
    )
    tags = store.list_tags()
    spent = float(stats.get("estimated_cost_usd") or 0.0)
    budget_info: dict[str, Any] | None = None
    if budget_usd is not None and budget_usd > 0:
        ratio = spent / budget_usd
        pct = round(ratio * 100.0, 1)
        status = "over" if spent > budget_usd else ("warn" if ratio >= 0.8 else "ok")
        budget_info = {
            "limit_usd": round(budget_usd, 4),
            "spent_usd": round(spent, 4),
            "remaining_usd": round(budget_usd - spent, 4),
            "ratio": round(ratio, 4),
            "percent": pct,
            "status": status,
        }
    return {
        "agent": agent or "all",
        "since": since or "all-time",
        "stats": stats,
        "waste": waste,
        "budget": budget_info,
        "pinned_count": pinned_count,
        "tag_count": len(tags),
    }


def render_top_dashboard(
    snapshot: dict[str, Any],
    *,
    color: bool = True,
    width: int = 92,
) -> str:
    """Render a crisp, zero-dependency terminal dashboard with optional ANSI colors."""
    c_reset = "\033[0m" if color else ""
    c_bold = "\033[1m" if color else ""
    c_dim = "\033[2m" if color else ""
    c_cyan = "\033[36m" if color else ""
    c_green = "\033[32m" if color else ""
    c_yellow = "\033[33m" if color else ""
    c_red = "\033[31m" if color else ""
    c_blue = "\033[34m" if color else ""

    stats = snapshot["stats"]
    waste = snapshot["waste"]
    usage = stats.get("usage") or {}
    total_sessions = int(stats.get("total_sessions") or 0)
    total_tokens = int(usage.get("total_tokens") or 0)
    cache_ratio = float(usage.get("cache_hit_ratio") or 0.0)
    total_cost = float(stats.get("estimated_cost_usd") or 0.0)
    total_saved = float(stats.get("cache_savings_usd") or 0.0)
    total_errors = int(stats.get("total_errors") or 0)

    cache_pct = int(round(cache_ratio * 100))
    cache_color = c_green if cache_pct >= 70 else (c_yellow if cache_pct >= 40 else c_red)

    rule = "─" * max(60, min(width, 108))
    lines: list[str] = []

    scope = f"agent={snapshot['agent']}  window={snapshot['since']}"
    lines.append(f"{c_bold}{c_cyan}session-loom top{c_reset}  {c_dim}({scope}){c_reset}")
    lines.append(f"{c_dim}{rule}{c_reset}")
    saved_part = (
        f"  {c_bold}Cache Saved:{c_reset} {c_green}{_fmt_cost(total_saved)}{c_reset}"
        if total_saved > 0
        else ""
    )
    lines.append(
        f"  {c_bold}Sessions:{c_reset} {total_sessions:<5d} "
        f"{c_bold}Tokens:{c_reset} {_fmt_tokens(total_tokens):<8s} "
        f"{c_bold}Cache Hit:{c_reset} {cache_color}{cache_pct:>3d}%{c_reset}   "
        f"{c_bold}Est. Spend:{c_reset} {c_green}{_fmt_cost(total_cost)}{c_reset}"
        f"{saved_part}   "
        f"{c_dim}★{snapshot['pinned_count']} pinned · {snapshot['tag_count']} tags · {total_errors} err{c_reset}"
    )

    budget = snapshot.get("budget")
    if isinstance(budget, dict):
        b_status = str(budget.get("status") or "ok")
        b_col = c_red if b_status == "over" else (c_yellow if b_status == "warn" else c_green)
        b_tag = "OVER BUDGET" if b_status == "over" else ("NEAR LIMIT" if b_status == "warn" else "ON TRACK")
        b_bar = _bar(float(budget.get("ratio") or 0.0), width=22)
        lines.append(
            f"  {c_bold}Budget:{c_reset}   {b_col}{b_bar}  {budget['percent']:5.1f}%  "
            f"({_fmt_cost(budget['spent_usd'])} / {_fmt_cost(budget['limit_usd'])})  [{b_tag}]{c_reset}"
        )

    if total_sessions == 0:
        lines.append("")
        lines.append(
            f"  {c_yellow}No sessions match this filter.{c_reset} Try `session-loom sync` or widen `--since`."
        )
        return "\n".join(lines)

    # 1. By Agent
    by_agent = sorted(
        stats.get("by_agent") or [],
        key=lambda x: (-float(x.get("estimated_cost_usd") or 0.0), -int(x.get("total_tokens") or 0)),
    )
    if by_agent:
        lines.append("")
        lines.append(f"{c_bold}By Coding Agent{c_reset}")
        peak_tok = max(1, *(int(a.get("total_tokens") or 0) for a in by_agent))
        for a in by_agent[:8]:
            tok = int(a.get("total_tokens") or 0)
            bar = _bar(tok / peak_tok, width=18)
            lines.append(
                f"  {a['agent']:<12s} {c_blue}{bar}{c_reset} "
                f"{int(a['sessions']):>4d} sess  {_fmt_tokens(tok):>7s} tok  "
                f"{c_green}{_fmt_cost(float(a.get('estimated_cost_usd') or 0.0)):>8s}{c_reset}"
            )

    # 1b. By Model
    by_model = [
        m for m in (stats.get("by_model") or []) if str(m.get("model") or "").strip() not in {"", "(unknown)"}
    ]
    if by_model:
        lines.append("")
        lines.append(f"{c_bold}By Model{c_reset}")
        peak_m_cost = max(0.0001, *(float(m.get("estimated_cost_usd") or 0.0) for m in by_model))
        peak_m_tok = max(1, *(int(m.get("total_tokens") or 0) for m in by_model))
        for m in by_model[:6]:
            m_cost = float(m.get("estimated_cost_usd") or 0.0)
            m_tok = int(m.get("total_tokens") or 0)
            m_saved = float(m.get("cache_savings_usd") or 0.0)
            ratio = (m_cost / peak_m_cost) if m_cost > 0 else (m_tok / peak_m_tok)
            bar = _bar(ratio, width=16)
            saved_str = f"  {c_dim}saved {_fmt_cost(m_saved)}{c_reset}" if m_saved >= 0.001 else ""
            lines.append(
                f"  {str(m['model'])[:22]:<22s} {c_cyan}{bar}{c_reset} "
                f"{int(m['sessions']):>4d} sess  {_fmt_tokens(m_tok):>7s} tok  "
                f"{c_green}{_fmt_cost(m_cost):>8s}{c_reset}{saved_str}"
            )

    # 2. Daily Activity Sparkline
    by_day = stats.get("by_day") or []
    if by_day:
        lines.append("")
        vals = [float(d.get("total_tokens") or 0) for d in by_day[-24:]]
        spark = _sparkline(vals)
        peak_day = max(by_day[-24:], key=lambda d: int(d.get("total_tokens") or 0))
        first_d = by_day[-24:][0]["day"]
        last_d = by_day[-24:][-1]["day"]
        lines.append(
            f"{c_bold}Daily Token Trend{c_reset} {c_dim}({first_d} → {last_d}){c_reset}"
        )
        lines.append(
            f"  {c_cyan}{spark}{c_reset}   "
            f"Peak: {c_bold}{peak_day['day']}{c_reset} "
            f"({_fmt_tokens(int(peak_day['total_tokens']))} tok · {_fmt_cost(float(peak_day['estimated_cost_usd']))})"
        )

    # 3. Top Projects
    by_proj = sorted(
        stats.get("by_project") or [],
        key=lambda x: (-float(x.get("estimated_cost_usd") or 0.0), -int(x.get("sessions") or 0)),
    )
    if by_proj:
        lines.append("")
        lines.append(f"{c_bold}Top Projects{c_reset}")
        for p in by_proj[:5]:
            ags = ",".join((p.get("agents") or [])[:3])
            lines.append(
                f"  {str(p['project'])[:24]:<24s} {int(p['sessions']):>4d} sess  "
                f"{_fmt_tokens(int(p['total_tokens'])):>7s} tok  "
                f"{c_green}{_fmt_cost(float(p['estimated_cost_usd'])):>8s}{c_reset}  "
                f"{c_dim}[{ags}]{c_reset}"
            )

    # 4. Friction / Spend Watchlist
    if waste:
        lines.append("")
        lines.append(f"{c_bold}Friction & Spend Watchlist{c_reset}")
        for w in waste[:5]:
            grade = str(w.get("grade") or "A")
            g_col = c_green if grade == "A" else (c_cyan if grade == "B" else (c_yellow if grade == "C" else c_red))
            finding = str(w.get("top_finding") or "Clean run")[:34]
            lines.append(
                f"  {g_col}[{grade} {int(w.get('score') or 0):>3d}]{c_reset} "
                f"{str(w['agent']):<11s} {str(w['project'])[:16]:<16s} "
                f"{_fmt_cost(float(w.get('estimated_cost_usd') or 0.0)):>7s}  "
                f"{c_dim}{finding}{c_reset}"
            )

    lines.append(f"{c_dim}{rule}{c_reset}")
    return "\n".join(lines)
