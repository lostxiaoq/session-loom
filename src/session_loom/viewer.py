"""Rich terminal session timeline formatter (`session-loom show`).

Zero-dependency ANSI/plain-text session replay with 1-based turn range slicing,
role/tool/error filtering, automatic secret redaction, and prompt-cache metrics.
"""

from __future__ import annotations

import os
import sys

from .models import Session, Turn
from .pricing import estimate_cache_savings_usd
from .redactor import redact_text


def should_use_color(*, force_color: bool = False, no_color: bool = False) -> bool:
    """Resolve ANSI color enablement honoring explicit flags, NO_COLOR, and TTY."""
    if no_color:
        return False
    if force_color:
        return True
    if os.environ.get("NO_COLOR") is not None:
        return False
    try:
        return bool(sys.stdout.isatty())
    except Exception:
        return False


def parse_turn_range(spec: str) -> tuple[int, int | None]:
    """Parse a 1-based inclusive turn range (`5`, `2-8`, `5-`, `-10`) into 0-based slice bounds."""
    raw = (spec or "").strip()
    if not raw:
        raise ValueError("Empty turn range.")
    if "-" not in raw:
        n = int(raw)
        if n < 1:
            raise ValueError("Turn numbers are 1-based and must be >= 1.")
        return n - 1, n
    left, right = raw.split("-", 1)
    start = int(left) - 1 if left.strip() else 0
    end = int(right) if right.strip() else None
    if start < 0:
        raise ValueError("Turn start must be >= 1.")
    if end is not None and end < start + 1:
        raise ValueError("Turn range end must be >= start.")
    return start, end


def _fmt_tok(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _turn_has_error(t: Turn) -> bool:
    return any(tc.is_error for tc in t.tool_calls)


def format_session_terminal(
    session: Session,
    *,
    turns_spec: str | None = None,
    max_turns: int = 30,
    role: str | None = None,
    tools_only: bool = False,
    errors_only: bool = False,
    verbose: bool = False,
    redact: bool = True,
    color: bool = False,
    text_limit: int = 1200,
) -> str:
    """Format a session timeline cleanly for terminal display (ANSI or plain text)."""

    def c(code: str, s: str) -> str:
        return f"\x1b[{code}m{s}\x1b[0m" if color else s

    def clean(s: str) -> str:
        return redact_text(s, anonymize_home=True).text if redact else s

    saved_usd = estimate_cache_savings_usd(session.model, session.usage)
    cache_pct = int(round(session.usage.cache_hit_ratio * 100))

    lines: list[str] = []
    badge = c("1;36", f"[{session.agent}]")
    title = c("1", clean(session.title or session.id))
    lines.append(f"{badge} {c('2', session.id)}  {title}")

    err_str = c("1;31", f"{session.error_count} err") if session.error_count else c("32", "0 err")
    saved_str = c("32", f"Saved: ${saved_usd:.2f}") if saved_usd >= 0.005 else f"Saved: ${saved_usd:.2f}"
    lines.append(
        f"Project: {c('1', session.project or '(unknown)')}  "
        f"Model: {session.model or 'n/a'}  "
        f"Turns: {session.turn_count}  Tools: {session.tool_call_count} ({err_str})"
    )
    lines.append(
        f"Tokens: {_fmt_tok(session.usage.total_tokens)}  "
        f"Cache: {cache_pct}%  "
        f"Est. Cost: ${session.estimated_cost_usd:.3f}  "
        f"{saved_str}"
    )
    if session.files_edited:
        shown_files = [clean(f) for f in session.files_edited[:5]]
        more = f" (+{len(session.files_edited) - 5} more)" if len(session.files_edited) > 5 else ""
        lines.append(c("2", f"Edited: {', '.join(shown_files)}{more}"))
    lines.append(c("2", "-" * 82))

    selected: list[Turn] = list(session.turns)
    if turns_spec:
        start, end = parse_turn_range(turns_spec)
        selected = [t for t in selected if t.index >= start and (end is None or t.index < end)]
    if role:
        selected = [t for t in selected if t.role == role]
    if tools_only:
        selected = [t for t in selected if t.tool_calls]
    if errors_only:
        selected = [t for t in selected if _turn_has_error(t)]

    total_matched = len(selected)
    visible = selected[: max(1, max_turns)] if max_turns > 0 else selected

    if not visible:
        lines.append(c("2", "No turns match the current filter."))
        return "\n".join(lines)

    role_colors = {"user": "1;36", "assistant": "1;32", "tool": "1;33", "system": "1;35"}

    for t in visible:
        rc = role_colors.get(t.role, "1")
        ts = f" {c('2', t.timestamp)}" if t.timestamp else ""
        lines.append(f"\n{c(rc, f'#{t.index + 1} [{t.role.upper()}]')}{ts}")
        if t.text:
            body = clean(t.text)
            if len(body) > text_limit:
                body = body[:text_limit] + c("2", f"\n... ({len(body) - text_limit} chars truncated)")
            lines.append(body)
        for tc in t.tool_calls:
            if errors_only and not tc.is_error:
                continue
            flag = f" {c('1;31', '[ERR]')}" if tc.is_error else ""
            kind_tag = c("2", f"[{tc.kind}] ") if tc.kind and tc.kind != "other" else ""
            arg_txt = clean(tc.arguments_preview)
            lines.append(f"  {c('33', '->')} {kind_tag}{c('1', tc.name)}({arg_txt}){flag}")
            if (tc.is_error or verbose) and tc.output_preview:
                out_lim = 400 if verbose else 220
                out_txt = clean(tc.output_preview).replace("\n", " ").strip()[:out_lim]
                prefix = c("31", "     err: ") if tc.is_error else c("2", "     out: ")
                lines.append(f"{prefix}{out_txt}")

    if len(visible) < total_matched:
        lines.append(
            "\n"
            + c(
                "2",
                f"... showing {len(visible)} of {total_matched} matching turns "
                f"(pass --max-turns {total_matched} or --turns N-M to inspect more).",
            )
        )
    return "\n".join(lines)
