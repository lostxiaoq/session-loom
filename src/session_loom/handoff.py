"""Deterministic, token-budgeted cross-agent handoff brief generator (zero LLM calls)."""

from __future__ import annotations

import json
from typing import Any

from .models import Session
from .redactor import redact_str


def _estimate_tokens(text: str) -> int:
    # Conservative ~3.6 chars/token heuristic covering both English and CJK.
    return max(1, int(len(text) / 3.6))


def _trim_to_chars(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max(0, max_chars - 16)].rstrip() + "\n… [truncated]"


def generate_handoff(
    session: Session,
    *,
    token_budget: int = 1800,
    fmt: str = "markdown",
    redact: bool = True,
) -> str:
    """Build a crisp handoff brief so another coding agent can continue seamlessly."""
    clean = (lambda s: redact_str(s, anonymize_home=True)) if redact else (lambda s: s)

    user_prompts = [
        clean(t.text).strip()
        for t in session.turns
        if t.role == "user" and t.text.strip()
    ]
    assistant_replies = [
        clean(t.text).strip()
        for t in session.turns
        if t.role == "assistant" and t.text.strip()
    ]

    failed_tools = [
        {
            "name": tc.name,
            "target": clean(tc.command or tc.file_path or tc.arguments_preview),
            "output": clean(tc.output_preview),
        }
        for t in session.turns
        for tc in t.tool_calls
        if tc.is_error
    ]

    files_edited = [clean(p) for p in session.files_edited]
    files_read = [clean(p) for p in session.files_read if p not in session.files_edited]
    commands = [clean(c) for c in session.commands_run]

    structured: dict[str, Any] = {
        "session_id": session.id,
        "source_agent": session.agent,
        "title": clean(session.title),
        "project": clean(session.project),
        "cwd": clean(session.cwd),
        "git_branch": session.git_branch,
        "model": session.model,
        "updated_at": session.updated_at,
        "turn_count": session.turn_count,
        "tool_call_count": session.tool_call_count,
        "initial_goal": _trim_to_chars(user_prompts[0], 700) if user_prompts else "",
        "recent_user_requests": [_trim_to_chars(p, 320) for p in user_prompts[-3:]],
        "files_edited": files_edited[:20],
        "files_read": files_read[:15],
        "recent_commands": commands[-12:],
        "unresolved_or_failed_tools": failed_tools[-6:],
        "latest_agent_summary": _trim_to_chars(assistant_replies[-1], 1400)
        if assistant_replies
        else "",
    }

    if fmt == "json":
        return json.dumps(structured, indent=2, ensure_ascii=False)

    char_budget = max(600, int(token_budget * 3.6))

    if fmt == "xml":
        lines = [
            f'<session_handoff source_agent="{session.agent}" session_id="{session.id}">',
            f"  <title>{structured['title']}</title>",
            f"  <project cwd=\"{structured['cwd']}\" branch=\"{structured['git_branch']}\">{structured['project']}</project>",
            f"  <goal>{structured['initial_goal']}</goal>",
        ]
        if structured["files_edited"]:
            lines.append("  <files_edited>")
            for f in structured["files_edited"]:
                lines.append(f"    <file>{f}</file>")
            lines.append("  </files_edited>")
        if structured["recent_commands"]:
            lines.append("  <recent_commands>")
            for c in structured["recent_commands"]:
                lines.append(f"    <cmd>{c}</cmd>")
            lines.append("  </recent_commands>")
        if structured["unresolved_or_failed_tools"]:
            lines.append("  <errors>")
            for e in structured["unresolved_or_failed_tools"]:
                lines.append(f"    <error tool=\"{e['name']}\">{e['target']} :: {e['output']}</error>")
            lines.append("  </errors>")
        if structured["latest_agent_summary"]:
            lines.append(f"  <latest_status>{structured['latest_agent_summary']}</latest_status>")
        lines.append("</session_handoff>")
        return _trim_to_chars("\n".join(lines), char_budget)

    # Default: crisp Markdown brief ready to paste into any coding agent
    sections: list[str] = [
        f"# Cross-Agent Handoff Brief — {structured['title']}",
        "",
        f"- **Source agent**: `{session.agent}` (`{session.id}`)",
        f"- **Project / CWD**: `{structured['project']}` (`{structured['cwd'] or 'n/a'}`"
        + (f", branch `{session.git_branch}`" if session.git_branch else "")
        + ")",
        f"- **Activity**: {session.turn_count} turns, {session.tool_call_count} tool calls, last updated `{session.updated_at or 'unknown'}`",
    ]

    if structured["initial_goal"]:
        sections.extend(["", "## Original Goal", structured["initial_goal"]])

    if len(user_prompts) > 1:
        sections.append("")
        sections.append("## Recent User Directives")
        for req in structured["recent_user_requests"]:
            sections.append(f"- {req.splitlines()[0]}")

    if structured["files_edited"]:
        sections.append("")
        sections.append("## Files Modified")
        for f in structured["files_edited"]:
            sections.append(f"- `{f}`")

    if structured["files_read"]:
        sections.append("")
        sections.append("## Key Files Inspected")
        for f in structured["files_read"][:10]:
            sections.append(f"- `{f}`")

    if structured["recent_commands"]:
        sections.append("")
        sections.append("## Recent Commands")
        for c in structured["recent_commands"][-8:]:
            sections.append(f"- `{c}`")

    if structured["unresolved_or_failed_tools"]:
        sections.append("")
        sections.append("## Recent Errors / Blockers")
        for e in structured["unresolved_or_failed_tools"][-5:]:
            out_line = (e["output"].splitlines()[0] if e["output"] else "").strip()
            sections.append(f"- **{e['name']}** (`{e['target']}`): {out_line}")

    if structured["latest_agent_summary"]:
        sections.extend(["", "## Latest State from Previous Agent", structured["latest_agent_summary"]])

    sections.extend(
        [
            "",
            "---",
            "*Continue from the state above. Verify modified files before making further edits.*",
        ]
    )

    body = "\n".join(sections)
    return _trim_to_chars(body, char_budget)
