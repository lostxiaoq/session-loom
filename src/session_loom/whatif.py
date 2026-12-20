"""What-If Model Cost Simulator (`session-loom whatif`).

Replays your real local token distribution (input, output, prompt-cache reads,
and cache writes) against major frontier and fast models to quantify exact
dollar deltas before switching models or coding agents.
"""

from __future__ import annotations

from typing import Any

from .models import TokenUsage
from .pricing import estimate_cache_savings_usd, estimate_cost_usd, get_model_rates
from .store import SessionStore, _parse_since_cutoff

DEFAULT_WHATIF_MODELS: tuple[tuple[str, str], ...] = (
    ("claude-opus-4", "Claude Opus 4"),
    ("claude-sonnet-4", "Claude Sonnet 4"),
    ("claude-haiku-4", "Claude Haiku 4"),
    ("gpt-5", "GPT-5"),
    ("gpt-5-mini", "GPT-5 mini"),
    ("gemini-3", "Gemini 3 Pro"),
    ("gemini-3-flash", "Gemini 3 Flash"),
    ("deepseek-r1", "DeepSeek R1"),
    ("deepseek", "DeepSeek V3"),
)

_LABEL_MAP: dict[str, str] = dict(DEFAULT_WHATIF_MODELS)


def _label_for(model: str) -> str:
    return _LABEL_MAP.get(model.lower(), model)


def simulate_model_costs(
    store: SessionStore,
    *,
    models: list[str] | None = None,
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
) -> dict[str, Any]:
    """Re-price indexed sessions under each candidate model keeping exact token splits."""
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
    rows = store._conn.execute(
        f"""
        SELECT input_tokens, output_tokens, cache_read_tokens, cache_write_tokens,
               reasoning_tokens, estimated_cost_usd
        FROM sessions {where}
        """,
        tuple(params),
    ).fetchall()

    total_usage = TokenUsage()
    actual_cost = 0.0
    for r in rows:
        total_usage.add(
            TokenUsage(
                input_tokens=int(r["input_tokens"] or 0),
                output_tokens=int(r["output_tokens"] or 0),
                cache_read_tokens=int(r["cache_read_tokens"] or 0),
                cache_write_tokens=int(r["cache_write_tokens"] or 0),
                reasoning_tokens=int(r["reasoning_tokens"] or 0),
            )
        )
        actual_cost += float(r["estimated_cost_usd"] or 0.0)

    candidates = [m.strip() for m in models if m and m.strip()] if models else [m for m, _ in DEFAULT_WHATIF_MODELS]
    # Deduplicate preserving order
    seen: set[str] = set()
    unique_models: list[str] = []
    for m in candidates:
        key = m.lower()
        if key not in seen:
            seen.add(key)
            unique_models.append(m)

    scenarios: list[dict[str, Any]] = []
    for m in unique_models:
        sim_cost = estimate_cost_usd(m, total_usage)
        sim_saved = estimate_cache_savings_usd(m, total_usage)
        delta_usd = sim_cost - actual_cost
        delta_pct = ((delta_usd / actual_cost) * 100.0) if actual_cost > 1e-9 else 0.0
        inp_r, out_r, cr_r, cw_r = get_model_rates(m)
        scenarios.append(
            {
                "model": m,
                "label": _label_for(m),
                "simulated_cost_usd": round(sim_cost, 4),
                "delta_usd": round(delta_usd, 4),
                "delta_pct": round(delta_pct, 1),
                "cache_savings_usd": round(sim_saved, 4),
                "rates_per_1m": {
                    "input": inp_r,
                    "output": out_r,
                    "cache_read": cr_r,
                    "cache_write": cw_r,
                },
            }
        )

    scenarios.sort(key=lambda x: (x["simulated_cost_usd"], x["model"]))

    return {
        "session_count": len(rows),
        "actual_cost_usd": round(actual_cost, 4),
        "usage": {
            "input_tokens": total_usage.input_tokens,
            "output_tokens": total_usage.output_tokens,
            "cache_read_tokens": total_usage.cache_read_tokens,
            "cache_write_tokens": total_usage.cache_write_tokens,
            "total_tokens": total_usage.total_tokens,
            "cache_hit_ratio": round(total_usage.cache_hit_ratio, 4),
        },
        "filters": {"agent": agent, "project": project, "since": since},
        "scenarios": scenarios,
    }


def _fmt_tok(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _fmt_usd(v: float) -> str:
    av = abs(v)
    if av >= 1000:
        s = f"${av:,.0f}"
    elif av >= 10:
        s = f"${av:.1f}"
    else:
        s = f"${av:.2f}"
    return f"-{s}" if v < 0 else s


def format_whatif_text(report: dict[str, Any]) -> str:
    """Format What-If Model Cost Simulation as a crisp terminal comparison table."""
    n = int(report.get("session_count") or 0)
    if n == 0:
        return "No sessions match this filter."
    usage = report["usage"]
    actual = float(report.get("actual_cost_usd") or 0.0)
    cache_pct = int(round(float(usage.get("cache_hit_ratio") or 0.0) * 100))
    lines = [
        f"What-If Model Cost Simulator  ({n} sessions · {_fmt_tok(usage['total_tokens'])} tokens · {cache_pct}% cache hit)",
        f"Actual Est. Spend: {_fmt_usd(actual)}  (re-pricing exact input/output/cache_read/cache_write split)",
        "",
        f"{'Model':<18s} {'Simulated':>10s} {'vs Actual':>11s} {'Delta %':>9s} {'Cache Saved':>12s}  Relative Cost",
        "-" * 82,
    ]
    scenarios = report.get("scenarios") or []
    max_cost = max([actual, *(float(s["simulated_cost_usd"]) for s in scenarios)], default=0.0001)
    max_cost = max(max_cost, 0.0001)
    for sc in scenarios:
        sim = float(sc["simulated_cost_usd"])
        d_usd = float(sc["delta_usd"])
        d_pct = float(sc["delta_pct"])
        sign = "+" if d_usd > 0 else ""
        d_usd_s = f"{sign}{_fmt_usd(d_usd)}" if d_usd != 0 else "$0.00"
        d_pct_s = f"{d_pct:+.1f}%" if actual > 1e-9 else "n/a"
        bar_len = max(1, int(round((sim / max_cost) * 18))) if sim > 0 else 0
        bar = "█" * bar_len
        lines.append(
            f"{str(sc['label'])[:18]:<18s} {_fmt_usd(sim):>10s} {d_usd_s:>11s} "
            f"{d_pct_s:>9s} {_fmt_usd(float(sc['cache_savings_usd'])):>12s}  {bar}"
        )
    return "\n".join(lines)
