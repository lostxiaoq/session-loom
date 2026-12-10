"""Shared helpers for normalizing paths, timestamps, titles, and tool calls."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..models import Session, TokenUsage, ToolCall
from ..pricing import estimate_cost_usd

_WRAPPER_BLOCK_RE = re.compile(
    r"<(?:session_context|recommended_context|recommended_plugins|environment_context|permissions(?:\s+instructions)?|user_instructions|ADDITIONAL_METADATA|SYSTEM_MESSAGE|CONTEXT_SUMMARY|system-reminder|local-command-caveat|pasted_content)[^>]*>[\s\S]*?</(?:session_context|recommended_context|recommended_plugins|environment_context|permissions(?:\s+instructions)?|user_instructions|ADDITIONAL_METADATA|SYSTEM_MESSAGE|CONTEXT_SUMMARY|system-reminder|local-command-caveat|pasted_content)>",
    re.IGNORECASE,
)
_TAG_STRIP_RE = re.compile(
    r"</?(?:USER_REQUEST|SYSTEM_MESSAGE|CONTEXT_SUMMARY|ADDITIONAL_METADATA|system-reminder|command-name|command-message|local-command-stdout|session_context|recommended_context|recommended_plugins|pasted_content|turn_aborted)[^>]*>",
    re.IGNORECASE,
)
_BOILERPLATE_PREFIXES = (
    "the following is a <system_message>",
    "the following is the codex agent history",
    "the current local time is:",
    "# agents.md instructions",
    "agents.md instructions",
    "background (from the session that started",
    "files mentioned by the user:",
    "this session is being continued from a previous conversation",
    "<environment_context>",
    "<permissions instructions>",
    "<turn_aborted>",
)
_SCHEDULED_TASK_RE = re.compile(r'<scheduled-task\b[^>]*\bname="([^"]+)"[^>]*>', re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")

_READ_TOOLS = {
    "read",
    "read_file",
    "view_file",
    "view_file_outline",
    "view_code_item",
    "cat",
    "get_file",
    "open_file",
}
_WRITE_TOOLS = {
    "write",
    "write_file",
    "write_to_file",
    "edit",
    "edit_file",
    "replace_file_content",
    "multi_replace_file_content",
    "apply_patch",
    "patch",
    "notebookedit",
    "str_replace_editor",
}
_SHELL_TOOLS = {
    "bash",
    "shell",
    "exec_command",
    "run_command",
    "run_shell_command",
    "terminal",
    "command",
}
_SEARCH_TOOLS = {
    "grep",
    "grep_search",
    "glob",
    "find_by_name",
    "ripgrep",
    "search_files",
    "list_dir",
    "ls",
}
_WEB_TOOLS = {
    "websearch",
    "webfetch",
    "search_web",
    "read_url_content",
    "fetch",
}


def normalize_timestamp(value: Any) -> str:
    """Convert ISO strings or epoch seconds/milliseconds to ISO-8601 UTC."""
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1e12:
            ts /= 1000.0
        if ts <= 0:
            return ""
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (OSError, OverflowError, ValueError):
            return ""
    s = str(value).strip()
    if not s:
        return ""
    if s.isdigit():
        return normalize_timestamp(int(s))
    return s


def preview_text(text: str, limit: int = 320) -> str:
    if not text:
        return ""
    s = text.strip()
    if len(s) <= limit:
        return s
    return s[: limit - 1].rstrip() + "…"


def derive_title(raw: str, fallback: str = "Untitled session") -> str:
    if not raw:
        return fallback
    m_sched = _SCHEDULED_TASK_RE.search(raw)
    if m_sched:
        return preview_text(f"Scheduled task: {m_sched.group(1).strip()}", 96)
    stripped_blocks = _WRAPPER_BLOCK_RE.sub(" ", raw)
    cleaned = _TAG_STRIP_RE.sub(" ", stripped_blocks)
    for line in cleaned.splitlines():
        candidate = _WHITESPACE_RE.sub(" ", line).strip(" #>-*`")
        low = candidate.lower()
        if len(candidate) < 3:
            continue
        if any(low.startswith(p) for p in _BOILERPLATE_PREFIXES):
            continue
        if candidate.startswith("<") and candidate.endswith(">"):
            continue
        return preview_text(candidate, 96)
    collapsed = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return preview_text(collapsed, 96) if collapsed else fallback


def infer_project_from_paths(paths: list[str]) -> str:
    """Infer a project/workspace name from file paths when a session lacks explicit cwd."""
    candidates: list[str] = []
    home = os.path.expanduser("~").rstrip("/")
    skip_dirs = {
        "",
        "Users",
        "home",
        "tmp",
        "var",
        "private",
        "opt",
        "etc",
        "src",
        "tests",
        "test",
        "docs",
        "lib",
        "packages",
        "apps",
        "Documents",
        "Desktop",
        "Downloads",
        "repos",
        "staged-prs",
        "workspace",
        "projects",
        ".gemini",
        ".claude",
        ".codex",
    }
    for raw in paths:
        if not raw or not raw.startswith("/"):
            continue
        rel = raw[len(home) + 1 :] if home and raw.startswith(home + "/") else raw.lstrip("/")
        parts = [p for p in rel.split("/") if p]
        # Prefer the segment right after workspace containers like `repos/<name>` or `staged-prs/<name>`
        for i, seg in enumerate(parts[:-1]):
            if seg in ("repos", "staged-prs", "workspace", "projects", "Documents") and i + 1 < len(parts) - 1:
                nxt = parts[i + 1]
                if nxt not in skip_dirs and not nxt.startswith("."):
                    candidates.append(nxt)
                    break
        else:
            for seg in parts[:-1]:
                if seg not in skip_dirs and not seg.startswith("."):
                    candidates.append(seg)
                    break
    if not candidates:
        return ""
    # Pick most frequent inferred workspace directory
    counts: dict[str, int] = {}
    for c in candidates:
        counts[c] = counts.get(c, 0) + 1
    return max(counts.items(), key=lambda kv: kv[1])[0]


def derive_project(cwd: str, fallback: str = "") -> str:
    if cwd:
        norm = cwd.rstrip("/\\")
        if norm:
            base = os.path.basename(norm)
            if base:
                return base
    return fallback


def _unquote_scalar(value: str) -> str:
    """Decode JSON-double-encoded or outer-quoted scalar strings (e.g. '\"/path/to/file.py\"')."""
    s = value.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        try:
            decoded = json.loads(s)
            if isinstance(decoded, str):
                return decoded.strip()
        except json.JSONDecodeError:
            pass
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        return s[1:-1].strip()
    return s


def classify_tool(name: str, args: dict[str, Any] | None = None) -> tuple[str, str, str]:
    """Return (kind, file_path, command) for a tool invocation."""
    low = (name or "").lower().strip()
    args = args or {}

    file_path = ""
    for k in (
        "file_path",
        "filePath",
        "path",
        "Path",
        "TargetFile",
        "target_file",
        "target_path",
        "AbsolutePath",
        "filename",
        "file",
    ):
        v = args.get(k)
        if isinstance(v, str) and v.strip():
            file_path = _unquote_scalar(v)
            break

    command = ""
    for k in ("command", "CommandLine", "cmd", "script"):
        v = args.get(k)
        if isinstance(v, str) and v.strip():
            command = _unquote_scalar(v)
            break

    # Extract target path from apply_patch payloads if present.
    if not file_path and low == "apply_patch":
        patch_text = str(args.get("input") or args.get("patch") or "")
        m = re.search(r"\*\*\* (?:Update|Add|Delete) File:\s*(.+)", patch_text)
        if m:
            file_path = m.group(1).strip()

    if low in _WRITE_TOOLS or "edit" in low or "write" in low or "patch" in low:
        kind = "write"
    elif low in _READ_TOOLS or low.startswith("read_") or low.startswith("view_"):
        kind = "read"
    elif low in _SHELL_TOOLS or "bash" in low or "shell" in low or "command" in low:
        kind = "shell"
    elif low in _SEARCH_TOOLS or "grep" in low or "glob" in low or "find" in low:
        kind = "search"
    elif low in _WEB_TOOLS or "web" in low or "url" in low:
        kind = "web"
    else:
        kind = "other"

    return kind, file_path, command


def parse_args_dict(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        s = raw.strip()
        if s.startswith("{"):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
        return {"input": s} if s else {}
    return {}


def make_tool_call(
    name: str,
    raw_args: Any,
    call_id: str = "",
    output: str = "",
    is_error: bool = False,
) -> ToolCall:
    args = parse_args_dict(raw_args)
    kind, file_path, command = classify_tool(name, args)
    if command:
        arg_preview = preview_text(command, 240)
    elif file_path:
        arg_preview = preview_text(file_path, 240)
    elif isinstance(raw_args, str):
        arg_preview = preview_text(raw_args, 240)
    else:
        try:
            arg_preview = preview_text(json.dumps(args, ensure_ascii=False), 240)
        except TypeError:
            arg_preview = preview_text(str(args), 240)

    return ToolCall(
        name=name or "tool",
        call_id=call_id,
        arguments_preview=arg_preview,
        output_preview=preview_text(output, 400),
        is_error=is_error,
        file_path=file_path,
        command=command,
        kind=kind,
    )


def finalize_session(session: Session, source: Path | None = None) -> Session:
    """Compute aggregated token usage, files, commands, title, timestamps, and cost."""
    if source is not None and source.exists():
        st = source.stat()
        session.file_mtime = st.st_mtime
        session.file_size = st.st_size
        if not session.updated_at:
            session.updated_at = normalize_timestamp(st.st_mtime)

    files_read: list[str] = []
    files_edited: list[str] = []
    commands_run: list[str] = []
    seen_read: set[str] = set()
    seen_edit: set[str] = set()
    seen_cmd: set[str] = set()

    turn_usage = TokenUsage()
    first_user_text = ""
    last_model = session.model
    first_ts = session.started_at
    last_ts = session.updated_at

    for idx, turn in enumerate(session.turns):
        turn.index = idx
        if turn.timestamp:
            if not first_ts:
                first_ts = turn.timestamp
            if not last_ts or turn.timestamp > last_ts:
                last_ts = turn.timestamp
        if turn.model:
            last_model = turn.model
        if turn.role == "user" and not first_user_text and turn.text.strip():
            candidate = derive_title(turn.text, fallback="")
            if candidate:
                first_user_text = candidate
        turn_usage.add(turn.usage)
        for tc in turn.tool_calls:
            if tc.file_path:
                if tc.kind == "write":
                    if tc.file_path not in seen_edit:
                        seen_edit.add(tc.file_path)
                        files_edited.append(tc.file_path)
                elif tc.kind == "read" and tc.file_path not in seen_read:
                    seen_read.add(tc.file_path)
                    files_read.append(tc.file_path)
            if tc.command:
                cmd = preview_text(tc.command, 160)
                if cmd not in seen_cmd:
                    seen_cmd.add(cmd)
                    commands_run.append(cmd)

    if session.usage.total_tokens == 0 and turn_usage.total_tokens > 0:
        session.usage = turn_usage

    session.files_read = files_read
    session.files_edited = files_edited
    session.commands_run = commands_run
    session.model = last_model
    session.started_at = first_ts or last_ts
    session.updated_at = last_ts or first_ts
    if not session.project:
        inferred = infer_project_from_paths(files_edited + files_read)
        session.project = derive_project(session.cwd, fallback=inferred or session.agent)
    if not session.title:
        session.title = first_user_text or f"{session.agent} session"
    if session.estimated_cost_usd <= 0:
        session.estimated_cost_usd = estimate_cost_usd(session.model, session.usage)
    return session


def detect_error_output(text: str) -> bool:
    if not text:
        return False
    low = text[:400].lower()
    return (
        "traceback (most recent call last)" in low
        or "command exited with code " in low
        and "command exited with code 0" not in low
        or "exit code: " in low
        and "exit code: 0" not in low
        or low.startswith("error:")
        or "assertionerror" in low
    )
