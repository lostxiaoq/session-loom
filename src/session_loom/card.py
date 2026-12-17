"""Generate a studio-grade, zero-dependency 1200x630 SVG 'AI Coding Wrapped' developer card."""

from __future__ import annotations

import datetime as dt
import html
import json
from collections import Counter
from typing import Any

from .models import TokenUsage
from .pricing import estimate_cache_savings_usd
from .redactor import redact_str
from .store import SessionStore

AGENT_COLORS: dict[str, str] = {
    "claude": "#d97757",
    "codex": "#10b981",
    "cursor": "#6366f1",
    "copilot": "#0ea5e9",
    "antigravity": "#3b82f6",
    "gemini": "#06b6d4",
    "cline": "#ec4899",
    "roo": "#f43f5e",
    "kilo": "#eab308",
    "continue": "#8b5cf6",
    "opencode": "#f59e0b",
    "goose": "#38bdf8",
    "crush": "#f472b6",
    "aider": "#84cc16",
    "pi": "#a855f7",
    "hermes": "#14b8a6",
}

PALETTES: dict[str, dict[str, Any]] = {
    "dark": {
        "bg": "#0d1117",
        "panel": "#151b23",
        "border": "#262d37",
        "ink": "#e6edf3",
        "muted": "#8b949e",
        "pill_bg": "#1f2732",
        "accent": "#3b82f6",
        "heat": ["#1c232e", "#163d2d", "#1f6f4a", "#2ea068", "#56d38c"],
    },
    "light": {
        "bg": "#faf8f5",
        "panel": "#ffffff",
        "border": "#e4dfd7",
        "ink": "#1f2328",
        "muted": "#656d76",
        "pill_bg": "#f1ece3",
        "accent": "#2563eb",
        "heat": ["#ebe6dd", "#bbf7d0", "#4ade80", "#16a34a", "#15803d"],
    },
}


def _fmt_num(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _esc(text: str, max_len: int = 44) -> str:
    clean = redact_str(text or "").strip()
    if len(clean) > max_len:
        clean = clean[: max_len - 1] + "…"
    return html.escape(clean, quote=True)


def _basename(path: str) -> str:
    parts = [p for p in path.replace("\\", "/").split("/") if p]
    if len(parts) >= 2:
        return "/".join(parts[-2:])
    return parts[-1] if parts else path


def compute_card_data(
    store: SessionStore,
    *,
    days: int | None = None,
    today: dt.date | None = None,
) -> dict[str, Any]:
    """Aggregate local session metrics for the shareable SVG developer card."""
    ref_day = today or dt.date.today()
    cutoff = (ref_day - dt.timedelta(days=days)).isoformat() if days and days > 0 else None

    rows = store._conn.execute("SELECT * FROM sessions").fetchall()

    total_usage = TokenUsage()
    total_sessions = 0
    total_turns = 0
    total_tools = 0
    total_errors = 0
    total_cost = 0.0
    total_cache_savings = 0.0

    by_agent: Counter[str] = Counter()
    by_project: Counter[str] = Counter()
    by_day: Counter[str] = Counter()
    file_edits: Counter[str] = Counter()
    latest_day: str = ""

    for r in rows:
        day_str = (r["updated_at"] or "")[:10]
        if cutoff and day_str and day_str < cutoff:
            continue
        total_sessions += 1
        total_turns += int(r["turn_count"] or 0)
        total_tools += int(r["tool_call_count"] or 0)
        total_errors += int(r["error_count"] or 0)
        total_cost += float(r["estimated_cost_usd"] or 0.0)
        row_usage = TokenUsage(
            input_tokens=int(r["input_tokens"] or 0),
            output_tokens=int(r["output_tokens"] or 0),
            cache_read_tokens=int(r["cache_read_tokens"] or 0),
            cache_write_tokens=int(r["cache_write_tokens"] or 0),
            reasoning_tokens=int(r["reasoning_tokens"] or 0),
        )
        total_usage.add(row_usage)
        total_cache_savings += estimate_cache_savings_usd(str(r["model"] or ""), row_usage)
        by_agent[str(r["agent"])] += 1
        proj = str(r["project"] or "").strip()
        if proj and proj != "(unknown)":
            by_project[proj] += 1
        if len(day_str) == 10 and day_str[4] == "-":
            by_day[day_str] += 1
            if day_str > latest_day:
                latest_day = day_str
        for f in json.loads(r["files_edited_json"] or "[]"):
            if isinstance(f, str) and f.strip():
                file_edits[_basename(f.strip())] += 1

    # Anchor heatmap end date on ref_day (or latest_day if sample data is ahead/behind)
    end_day = ref_day
    if latest_day:
        try:
            ld = dt.date.fromisoformat(latest_day)
            if ld > end_day or (end_day - ld).days > 120:
                end_day = ld
        except ValueError:
            pass

    return {
        "days_window": days,
        "end_day": end_day.isoformat(),
        "total_sessions": total_sessions,
        "total_turns": total_turns,
        "total_tool_calls": total_tools,
        "total_errors": total_errors,
        "total_tokens": total_usage.total_tokens,
        "cache_hit_ratio": round(total_usage.cache_hit_ratio, 4),
        "estimated_cost_usd": round(total_cost, 2),
        "cache_savings_usd": round(total_cache_savings, 2),
        "agents": [{"agent": a, "sessions": c} for a, c in by_agent.most_common()],
        "top_projects": [{"project": p, "sessions": c} for p, c in by_project.most_common(4)],
        "top_files": [{"file": f, "sessions": c} for f, c in file_edits.most_common(4)],
        "by_day": dict(by_day),
    }


def render_card_svg(
    data: dict[str, Any],
    *,
    theme: str = "dark",
    title: str = "AI Coding Footprint",
) -> str:
    """Render a crisp 1200x630 Open-Graph-ready SVG card from card data."""
    p = PALETTES["light" if theme == "light" else "dark"]
    total_sessions = max(0, int(data.get("total_sessions", 0)))
    agents = data.get("agents") or []
    days_win = data.get("days_window")
    window_label = f"Last {days_win} days" if days_win else "All-time local archive"
    subtitle = f"{window_label} · {len(agents)} coding agent{'s' if len(agents) != 1 else ''} · 100% local"

    cache_pct = round(float(data.get("cache_hit_ratio", 0.0)) * 100)
    cost = float(data.get("estimated_cost_usd", 0.0))
    cache_savings = float(data.get("cache_savings_usd", 0.0))
    err_rate = (
        round((int(data.get("total_errors", 0)) / max(1, int(data.get("total_tool_calls", 0)))) * 100, 1)
        if data.get("total_tool_calls")
        else 0.0
    )

    cache_sub = f"saved ~${cache_savings:,.2f} vs uncached" if cache_savings >= 0.01 else "reused context across turns"
    # KPI tiles (x=40, total width 1120 -> 4 * 268 + 3 * 16 = 1120)
    kpis = [
        ("SESSIONS", _fmt_num(total_sessions), f"{_fmt_num(int(data.get('total_turns', 0)))} turns"),
        ("TOTAL TOKENS", _fmt_num(int(data.get("total_tokens", 0))), f"est. ${cost:,.2f} API eq."),
        ("PROMPT CACHE HIT", f"{cache_pct}%", cache_sub),
        ("TOOL CALLS", _fmt_num(int(data.get("total_tool_calls", 0))), f"{err_rate:.1f}% tool error rate"),
    ]
    kpi_svg: list[str] = []
    for idx, (label, val, sub) in enumerate(kpis):
        x = 40 + idx * 284
        kpi_svg.append(
            f'<rect x="{x}" y="114" width="268" height="98" rx="12" fill="{p["panel"]}" stroke="{p["border"]}" stroke-width="1"/>'
            f'<text x="{x + 18}" y="140" fill="{p["muted"]}" font-size="11" font-weight="600" letter-spacing="0.08em" class="mono">{_esc(label, 24)}</text>'
            f'<text x="{x + 18}" y="177" fill="{p["ink"]}" font-size="30" font-weight="700" class="mono">{_esc(val, 18)}</text>'
            f'<text x="{x + 18}" y="198" fill="{p["muted"]}" font-size="12" class="sans">{_esc(sub, 34)}</text>'
        )

    # Stacked agent bar (panel x=40, y=228, w=548, h=198)
    bar_x, bar_y, bar_w, bar_h = 62, 272, 504, 16
    bar_segs: list[str] = []
    cursor_x = float(bar_x)
    denom = max(1, total_sessions)
    for item in agents:
        seg_w = max(4.0, (item["sessions"] / denom) * bar_w)
        col = AGENT_COLORS.get(item["agent"], p["accent"])
        bar_segs.append(
            f'<rect x="{cursor_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{col}"/>'
        )
        cursor_x += seg_w
    if not bar_segs:
        bar_segs.append(
            f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="{p["border"]}"/>'
        )

    legend_svg: list[str] = []
    visible_agents = agents[:6]
    for idx, item in enumerate(visible_agents):
        col_idx = idx % 2
        row_idx = idx // 2
        lx = 62 + col_idx * 256
        ly = 316 + row_idx * 34
        pct = round((item["sessions"] / denom) * 100)
        col = AGENT_COLORS.get(item["agent"], p["accent"])
        legend_svg.append(
            f'<circle cx="{lx + 6}" cy="{ly - 4}" r="5" fill="{col}"/>'
            f'<text x="{lx + 20}" y="{ly}" fill="{p["ink"]}" font-size="14" font-weight="600" class="sans">{_esc(item["agent"], 16)}</text>'
            f'<text x="{lx + 238}" y="{ly}" text-anchor="end" fill="{p["muted"]}" font-size="13" class="mono">{item["sessions"]} ({pct}%)</text>'
        )

    # 20-week (140-day) GitHub-style Activity Heatmap (panel x=604, y=228, w=556, h=198)
    by_day: dict[str, int] = data.get("by_day") or {}
    end_day = dt.date.fromisoformat(str(data.get("end_day") or dt.date.today().isoformat()))
    # Align end_day to end of current week (Sunday) so rows are Mon..Sun
    days_to_sun = 6 - end_day.weekday()
    grid_end = end_day + dt.timedelta(days=days_to_sun)
    weeks = 20
    grid_start = grid_end - dt.timedelta(days=weeks * 7 - 1)
    max_day_cnt = max(by_day.values(), default=1)
    active_days = sum(1 for v in by_day.values() if v > 0)

    heat_cells: list[str] = []
    cell_size, cell_gap = 16, 5
    origin_x, origin_y = 688, 268
    for w in range(weeks):
        for d in range(7):
            cur = grid_start + dt.timedelta(days=w * 7 + d)
            cnt = int(by_day.get(cur.isoformat(), 0))
            if cnt <= 0:
                lvl = 0
            elif max_day_cnt <= 1:
                lvl = 3
            else:
                ratio = cnt / max_day_cnt
                lvl = 1 if ratio <= 0.25 else (2 if ratio <= 0.5 else (3 if ratio <= 0.75 else 4))
            cx = origin_x + w * (cell_size + cell_gap)
            cy = origin_y + d * (cell_size + cell_gap)
            heat_cells.append(
                f'<rect x="{cx}" y="{cy}" width="{cell_size}" height="{cell_size}" rx="3.5" fill="{p["heat"][lvl]}"/>'
            )

    day_labels = [(0, "M"), (2, "W"), (4, "F")]
    day_lbl_svg = [
        f'<text x="{origin_x - 12}" y="{origin_y + r * (cell_size + cell_gap) + 12}" text-anchor="end" fill="{p["muted"]}" font-size="11" class="mono">{lbl}</text>'
        for r, lbl in day_labels
    ]

    # Bottom panels (y=442, h=118): Left Top Projects, Right Hotspot Files
    proj_svg: list[str] = []
    projects = data.get("top_projects") or []
    for idx, pr in enumerate(projects[:4]):
        py = 486 + idx * 19
        proj_svg.append(
            f'<text x="62" y="{py}" fill="{p["ink"]}" font-size="13" class="mono">{_esc(pr["project"], 34)}</text>'
            f'<text x="566" y="{py}" text-anchor="end" fill="{p["muted"]}" font-size="12" class="mono">{pr["sessions"]} sess</text>'
        )
    if not proj_svg:
        proj_svg.append(f'<text x="62" y="492" fill="{p["muted"]}" font-size="13" class="sans">No project metadata detected yet</text>')

    files_svg: list[str] = []
    files = data.get("top_files") or []
    for idx, fl in enumerate(files[:4]):
        fy = 486 + idx * 19
        files_svg.append(
            f'<text x="626" y="{fy}" fill="{p["ink"]}" font-size="13" class="mono">{_esc(fl["file"], 38)}</text>'
            f'<text x="1138" y="{fy}" text-anchor="end" fill="{p["muted"]}" font-size="12" class="mono">{fl["sessions"]} edits</text>'
        )
    if not files_svg:
        files_svg.append(f'<text x="626" y="492" fill="{p["muted"]}" font-size="13" class="sans">No edited files indexed yet</text>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630" role="img" aria-label="{_esc(title, 60)}">
  <defs>
    <style>
      .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
      .mono {{ font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace; }}
    </style>
    <clipPath id="bar-clip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="8"/>
    </clipPath>
  </defs>

  <rect x="0" y="0" width="1200" height="630" rx="18" fill="{p["bg"]}"/>
  <rect x="1" y="1" width="1198" height="628" rx="17" fill="none" stroke="{p["border"]}" stroke-width="2"/>

  <!-- Header -->
  <rect x="40" y="34" width="10" height="44" rx="5" fill="{p["accent"]}"/>
  <text x="64" y="56" fill="{p["ink"]}" font-size="26" font-weight="700" class="sans">{_esc(title, 48)}</text>
  <text x="64" y="80" fill="{p["muted"]}" font-size="14" class="mono">{_esc(subtitle, 72)}</text>

  <rect x="962" y="38" width="198" height="36" rx="18" fill="{p["pill_bg"]}" stroke="{p["border"]}" stroke-width="1"/>
  <circle cx="984" cy="56" r="5" fill="#10b981"/>
  <text x="998" y="61" fill="{p["ink"]}" font-size="13" font-weight="600" class="mono">session-loom</text>

  <!-- 4 KPI Tiles -->
  {"".join(kpi_svg)}

  <!-- Left Panel: Coding Agent Stack -->
  <rect x="40" y="228" width="548" height="198" rx="12" fill="{p["panel"]}" stroke="{p["border"]}" stroke-width="1"/>
  <text x="62" y="256" fill="{p["muted"]}" font-size="11" font-weight="600" letter-spacing="0.08em" class="mono">MULTI-AGENT STACK</text>
  <g clip-path="url(#bar-clip)">{"".join(bar_segs)}</g>
  {"".join(legend_svg)}

  <!-- Right Panel: 20-Week Activity Heatmap -->
  <rect x="604" y="228" width="556" height="198" rx="12" fill="{p["panel"]}" stroke="{p["border"]}" stroke-width="1"/>
  <text x="626" y="254" fill="{p["muted"]}" font-size="11" font-weight="600" letter-spacing="0.08em" class="mono">ACTIVITY CADENCE (20 WEEKS)</text>
  <text x="1138" y="254" text-anchor="end" fill="{p["muted"]}" font-size="11" class="mono">{active_days} active day{"s" if active_days != 1 else ""}</text>
  {"".join(day_lbl_svg)}
  {"".join(heat_cells)}

  <!-- Bottom Panels: Top Projects & Hotspot Files -->
  <rect x="40" y="442" width="548" height="118" rx="12" fill="{p["panel"]}" stroke="{p["border"]}" stroke-width="1"/>
  <text x="62" y="466" fill="{p["muted"]}" font-size="11" font-weight="600" letter-spacing="0.08em" class="mono">TOP PROJECTS</text>
  {"".join(proj_svg)}

  <rect x="604" y="442" width="556" height="118" rx="12" fill="{p["panel"]}" stroke="{p["border"]}" stroke-width="1"/>
  <text x="626" y="466" fill="{p["muted"]}" font-size="11" font-weight="600" letter-spacing="0.08em" class="mono">HOTSPOT FILES (MOST EDITED)</text>
  {"".join(files_svg)}

  <!-- Footer Attribution -->
  <text x="40" y="596" fill="{p["muted"]}" font-size="12" class="mono">Generated locally ({_esc(str(data.get("end_day", "")), 16)}) · 0 cloud uploads · secrets auto-redacted</text>
  <text x="1160" y="596" text-anchor="end" fill="{p["muted"]}" font-size="12" font-weight="600" class="mono">github.com/lostxiaoq/session-loom</text>
</svg>
"""


def generate_card_svg(
    store: SessionStore,
    *,
    days: int | None = None,
    theme: str = "dark",
    title: str = "AI Coding Footprint",
    today: dt.date | None = None,
) -> str:
    """Compute local multi-agent stats and render a shareable 1200x630 SVG card."""
    data = compute_card_data(store, days=days, today=today)
    return render_card_svg(data, theme=theme, title=title)
