"""Session friction & token-waste diagnostics (retry loops, error streaks, cache efficiency)."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any

from .models import Session


@dataclass(slots=True)
class DiagnosticFinding:
    code: str
    severity: str  # info | warning | high
    title: str
    detail: str
    turn_indices: list[int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def diagnose_session(session: Session) -> dict[str, Any]:
    """Analyze a coding session for retry loops, error streaks, and context/cache waste."""
    findings: list[DiagnosticFinding] = []
    penalty = 0

    # 1. Detect repeated failing commands (retry loops)
    cmd_failures: dict[str, list[int]] = {}
    file_edits_by_turn: dict[str, list[int]] = {}
    error_turns: list[int] = []

    for t in session.turns:
        for tc in t.tool_calls:
            if tc.is_error:
                error_turns.append(t.index)
                if tc.command:
                    key = tc.command.split("\n", 1)[0][:100]
                    cmd_failures.setdefault(key, []).append(t.index)
            if tc.kind == "write" and tc.file_path:
                file_edits_by_turn.setdefault(tc.file_path, []).append(t.index)

    for cmd, idxs in cmd_failures.items():
        if len(idxs) >= 3:
            penalty += 20
            findings.append(
                DiagnosticFinding(
                    code="RETRY_LOOP_CMD",
                    severity="high",
                    title=f"Command failed {len(idxs)}× in a retry loop",
                    detail=f"`{cmd}` failed across turns {', '.join(f'#{i + 1}' for i in idxs[:6])}.",
                    turn_indices=idxs,
                )
            )

    # 2. Detect file thrashing (same file edited >= 5 times in one session)
    for fpath, idxs in file_edits_by_turn.items():
        if len(idxs) >= 5:
            penalty += 12
            findings.append(
                DiagnosticFinding(
                    code="FILE_THRASHING",
                    severity="warning",
                    title=f"High edit churn on {fpath.split('/')[-1]} ({len(idxs)} edits)",
                    detail=f"`{fpath}` was modified {len(idxs)} times; consider pausing to re-spec or add a unit test.",
                    turn_indices=idxs[:8],
                )
            )

    # 3. Detect error bursts
    if len(error_turns) >= 4:
        penalty += 15
        findings.append(
            DiagnosticFinding(
                code="ERROR_BURST",
                severity="warning",
                title=f"{len(error_turns)} tool errors detected",
                detail="Elevated tool failure rate suggests missing environment setup, stale assumptions, or unverified commands.",
                turn_indices=error_turns[:10],
            )
        )

    # 4. Cache efficiency check on substantial sessions (> 40K tokens)
    total_tok = session.usage.total_tokens
    cache_ratio = session.usage.cache_hit_ratio
    if total_tok >= 40_000 and cache_ratio < 0.35:
        penalty += 15
        findings.append(
            DiagnosticFinding(
                code="LOW_CACHE_HIT",
                severity="warning",
                title=f"Low prompt-cache hit ratio ({cache_ratio * 100:.0f}%)",
                detail=f"Session used {total_tok:,} tokens with only {cache_ratio * 100:.1f}% cache reads; frequent system/context mutations or long idle gaps break prefix caching.",
                turn_indices=[],
            )
        )

    # 5. Context bloat / spike check
    turn_totals = [(t.index, t.usage.total_tokens) for t in session.turns if t.usage.total_tokens > 0]
    if len(turn_totals) >= 4:
        sorted_vals = sorted(v for _, v in turn_totals)
        median = max(1, sorted_vals[len(sorted_vals) // 2])
        spikes = [idx for idx, val in turn_totals if val >= max(25_000, median * 3)]
        if spikes:
            penalty += 10
            findings.append(
                DiagnosticFinding(
                    code="TOKEN_SPIKE",
                    severity="info",
                    title=f"Context spike on {len(spikes)} turn(s) (>3× median)",
                    detail=f"Turns {', '.join(f'#{i + 1}' for i in spikes[:5])} exceeded 3× median turn size ({median:,} tok). Consider compacting or handing off.",
                    turn_indices=spikes[:8],
                )
            )

    # Tool distribution summary
    tool_counts = Counter(tc.kind for t in session.turns for tc in t.tool_calls)

    score = max(0, 100 - penalty)
    if score >= 85:
        grade = "A"
    elif score >= 70:
        grade = "B"
    elif score >= 50:
        grade = "C"
    else:
        grade = "D"

    return {
        "session_id": session.id,
        "score": score,
        "grade": grade,
        "findings": [f.to_dict() for f in findings],
        "tool_breakdown": dict(tool_counts),
        "cache_hit_ratio": round(cache_ratio, 4),
        "error_count": len(error_turns),
    }
