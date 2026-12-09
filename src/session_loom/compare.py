"""Side-by-side cross-agent session comparison (tokens, cache, cost, efficiency, file overlap)."""

from __future__ import annotations

from typing import Any

from .diagnostics import diagnose_session
from .models import Session
from .redactor import redact_str


def compare_sessions(left: Session, right: Session) -> dict[str, Any]:
    """Compare two coding sessions (e.g. Claude Code vs Codex, or two model runs)."""
    diag_l = diagnose_session(left)
    diag_r = diagnose_session(right)

    left_edits = {redact_str(p, anonymize_home=True) for p in left.files_edited}
    right_edits = {redact_str(p, anonymize_home=True) for p in right.files_edited}

    def _snap(s: Session, d: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": s.id,
            "agent": s.agent,
            "title": redact_str(s.title),
            "project": s.project,
            "model": s.model,
            "updated_at": s.updated_at,
            "turn_count": s.turn_count,
            "tool_call_count": s.tool_call_count,
            "error_count": s.error_count,
            "total_tokens": s.usage.total_tokens,
            "cache_hit_ratio": round(s.usage.cache_hit_ratio, 4),
            "estimated_cost_usd": round(s.estimated_cost_usd, 4),
            "efficiency_grade": d["grade"],
            "efficiency_score": d["score"],
        }

    return {
        "left": _snap(left, diag_l),
        "right": _snap(right, diag_r),
        "delta": {
            "turns": right.turn_count - left.turn_count,
            "tool_calls": right.tool_call_count - left.tool_call_count,
            "errors": right.error_count - left.error_count,
            "total_tokens": right.usage.total_tokens - left.usage.total_tokens,
            "cache_hit_ratio": round(right.usage.cache_hit_ratio - left.usage.cache_hit_ratio, 4),
            "estimated_cost_usd": round(right.estimated_cost_usd - left.estimated_cost_usd, 4),
            "efficiency_score": diag_r["score"] - diag_l["score"],
        },
        "files": {
            "shared_edited": sorted(left_edits & right_edits),
            "only_left_edited": sorted(left_edits - right_edits),
            "only_right_edited": sorted(right_edits - left_edits),
        },
    }


def format_comparison_markdown(diff: dict[str, Any]) -> str:
    left = diff["left"]
    right = diff["right"]
    delta = diff["delta"]
    files = diff["files"]

    def _sgn(val: float | int, fmt: str = "{:+d}") -> str:
        return fmt.format(val)

    lines = [
        "# Cross-Agent Session Comparison",
        "",
        "| Metric | Left (`" + left["agent"] + "`) | Right (`" + right["agent"] + "`) | Delta (R - L) |",
        "| :--- | ---: | ---: | ---: |",
        f"| Session | `{left['id'][:20]}` | `{right['id'][:20]}` | — |",
        f"| Model | `{left['model'] or 'n/a'}` | `{right['model'] or 'n/a'}` | — |",
        f"| Turns | {left['turn_count']} | {right['turn_count']} | {_sgn(delta['turns'])} |",
        f"| Tool Calls | {left['tool_call_count']} | {right['tool_call_count']} | {_sgn(delta['tool_calls'])} |",
        f"| Tool Errors | {left['error_count']} | {right['error_count']} | {_sgn(delta['errors'])} |",
        f"| Total Tokens | {left['total_tokens']:,} | {right['total_tokens']:,} | {_sgn(delta['total_tokens'], '{:+,d}')} |",
        f"| Cache Hit | {left['cache_hit_ratio'] * 100:.1f}% | {right['cache_hit_ratio'] * 100:.1f}% | {_sgn(delta['cache_hit_ratio'] * 100, '{:+.1f}%')} |",
        f"| Est. API Cost | ${left['estimated_cost_usd']:.4f} | ${right['estimated_cost_usd']:.4f} | {_sgn(delta['estimated_cost_usd'], '{:+.4f}')} |",
        f"| Efficiency | {left['efficiency_grade']} ({left['efficiency_score']}) | {right['efficiency_grade']} ({right['efficiency_score']}) | {_sgn(delta['efficiency_score'])} |",
        "",
    ]
    if files["shared_edited"]:
        lines.append("## Shared Edited Files")
        lines.extend(f"- `{p}`" for p in files["shared_edited"])
        lines.append("")
    if files["only_left_edited"]:
        lines.append(f"## Edited Only in Left (`{left['agent']}`)")
        lines.extend(f"- `{p}`" for p in files["only_left_edited"])
        lines.append("")
    if files["only_right_edited"]:
        lines.append(f"## Edited Only in Right (`{right['agent']}`)")
        lines.extend(f"- `{p}`" for p in files["only_right_edited"])
        lines.append("")
    return "\n".join(lines)
