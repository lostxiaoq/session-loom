"""Native session resume and cross-agent teleportation (`session-loom resume`)."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from typing import Any

from .handoff import generate_handoff
from .models import Session


def raw_session_uuid(session: Session) -> str:
    """Strip the `<agent>:` prefix from a normalized session ID."""
    if ":" in session.id:
        return session.id.split(":", 1)[1]
    return session.id


def copy_to_clipboard(text: str) -> tuple[bool, str]:
    """Copy text to the OS clipboard using native platform utilities (zero dependencies)."""
    candidates: list[list[str]] = []
    if sys.platform == "darwin":
        candidates.append(["pbcopy"])
    elif sys.platform == "win32":
        candidates.append(["clip"])
    else:
        candidates.extend([["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]])

    for cmd in candidates:
        exe = shutil.which(cmd[0])
        if not exe:
            continue
        try:
            proc = subprocess.run([exe, *cmd[1:]], input=text.encode("utf-8"), check=False, timeout=5)
            if proc.returncode == 0:
                return True, cmd[0]
        except (OSError, subprocess.SubprocessError):
            continue
    return False, ""


def build_resume_plan(
    session: Session,
    *,
    into: str | None = None,
    token_budget: int = 1400,
    redact: bool = True,
) -> dict[str, Any]:
    """Build either a native resume command or a cross-agent teleport command + brief."""
    target = (into or "").strip().lower()
    raw_id = raw_session_uuid(session)
    cwd = session.cwd if (session.cwd and os.path.isdir(os.path.expanduser(session.cwd))) else ""

    # Native resume when no cross-agent target is requested (or target matches source agent)
    if (not target or target == session.agent) and session.agent in ("claude", "codex"):
        if session.agent == "claude":
            argv = ["claude", "--resume", raw_id]
        else:
            argv = ["codex", "resume", raw_id]
        cmd_str = " ".join(shlex.quote(a) for a in argv)
        if cwd:
            cmd_str = f"cd {shlex.quote(cwd)} && {cmd_str}"
        return {
            "mode": "native",
            "source_agent": session.agent,
            "target_agent": session.agent,
            "session_id": session.id,
            "cwd": cwd,
            "argv": argv,
            "command": cmd_str,
            "handoff": "",
        }

    # Cross-agent teleport via deterministic redacted handoff brief
    brief = generate_handoff(session, token_budget=token_budget, fmt="markdown", redact=redact)
    dest = target or "claude"

    if dest == "claude":
        argv = ["claude", brief]
    elif dest == "codex":
        argv = ["codex", brief]
    elif dest == "gemini":
        argv = ["gemini", "-i", brief]
    elif dest == "opencode":
        argv = ["opencode", "run", brief]
    elif dest == "aider":
        argv = ["aider", "--message", brief]
    else:
        argv = []

    if argv:
        # Provide a clean, copyable command using a compact prompt invocation
        cmd_str = f"session-loom handoff {shlex.quote(session.id)} --budget {token_budget} | "
        if dest == "claude":
            cmd_str = f'claude "$(session-loom handoff {shlex.quote(session.id)} --budget {token_budget})"'
        elif dest == "codex":
            cmd_str = f'codex "$(session-loom handoff {shlex.quote(session.id)} --budget {token_budget})"'
        elif dest == "gemini":
            cmd_str = f'gemini -i "$(session-loom handoff {shlex.quote(session.id)} --budget {token_budget})"'
        elif dest == "opencode":
            cmd_str = f'opencode run "$(session-loom handoff {shlex.quote(session.id)} --budget {token_budget})"'
        elif dest == "aider":
            cmd_str = f'aider --message "$(session-loom handoff {shlex.quote(session.id)} --budget {token_budget})"'
        if cwd:
            cmd_str = f"cd {shlex.quote(cwd)} && {cmd_str}"
    else:
        cmd_str = f"session-loom handoff {shlex.quote(session.id)} --budget {token_budget}"

    return {
        "mode": "teleport",
        "source_agent": session.agent,
        "target_agent": dest,
        "session_id": session.id,
        "cwd": cwd,
        "argv": argv,
        "command": cmd_str,
        "handoff": brief,
    }
