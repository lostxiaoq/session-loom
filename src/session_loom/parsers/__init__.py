"""Auto-discovery and dispatch across all 16 supported local AI coding agents."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from ..models import Session
from .claude import parse_claude_session
from .codex import parse_codex_session
from .extra import (
    parse_aider_history,
    parse_cline_task,
    parse_continue_session,
    parse_copilot_session,
    parse_cursor_vscdb,
)
from .modern import parse_crush_db, parse_goose_source
from .others import (
    parse_antigravity_session,
    parse_gemini_cli_session,
    parse_hermes_db,
    parse_opencode_session,
    parse_pi_session,
)

SUPPORTED_AGENTS = (
    "claude",
    "codex",
    "cursor",
    "copilot",
    "antigravity",
    "gemini",
    "cline",
    "roo",
    "kilo",
    "continue",
    "opencode",
    "goose",
    "crush",
    "aider",
    "pi",
    "hermes",
)


@dataclass(slots=True)
class DiscoveredSource:
    agent: str
    path: Path


def default_agent_roots(home: Path | None = None) -> dict[str, Path]:
    base = home or Path(os.path.expanduser("~"))
    if sys.platform == "darwin":
        cursor_root = base / "Library" / "Application Support" / "Cursor" / "User"
        vscode_global = base / "Library" / "Application Support" / "Code" / "User" / "globalStorage"
    elif sys.platform == "win32":
        appdata = Path(os.environ.get("APPDATA", str(base / "AppData" / "Roaming")))
        cursor_root = appdata / "Cursor" / "User"
        vscode_global = appdata / "Code" / "User" / "globalStorage"
    else:
        cursor_root = base / ".config" / "Cursor" / "User"
        vscode_global = base / ".config" / "Code" / "User" / "globalStorage"

    if sys.platform == "win32":
        appdata_g = Path(os.environ.get("APPDATA", str(base / "AppData" / "Roaming")))
        goose_root = appdata_g / "Block" / "goose" / "data" / "sessions"
    else:
        goose_root = base / ".local" / "share" / "goose" / "sessions"

    return {
        "claude": base / ".claude" / "projects",
        "codex": base / ".codex" / "sessions",
        "cursor": cursor_root,
        "copilot": base / ".copilot" / "session-state",
        "antigravity": base / ".gemini" / "antigravity" / "brain",
        "gemini": base / ".gemini" / "tmp",
        "cline": vscode_global / "saoudrizwan.claude-dev" / "tasks",
        "roo": vscode_global / "rooveterinaryinc.roo-cline" / "tasks",
        "kilo": vscode_global / "kilocode.kilo-code" / "tasks",
        "continue": base / ".continue" / "sessions",
        "pi": base / ".pi",
        "hermes": base / ".hermes" / "state.db",
        "opencode": base / ".local" / "share" / "opencode" / "storage" / "session",
        "goose": goose_root,
        "crush": base / ".local" / "share" / "crush" / "crush.db",
        "aider": base / ".aider.chat.history.md",
    }


def discover_sources(
    *,
    agents: set[str] | None = None,
    roots: dict[str, Path] | None = None,
    home: Path | None = None,
) -> Iterator[DiscoveredSource]:
    """Yield local session files/databases across all enabled agents."""
    resolved = default_agent_roots(home)
    if roots:
        resolved.update(roots)

    enabled = agents or set(SUPPORTED_AGENTS)

    if "claude" in enabled and resolved["claude"].exists():
        for p in sorted(resolved["claude"].glob("*/*.jsonl")):
            if p.is_file() and not p.name.startswith("agent-"):
                yield DiscoveredSource("claude", p)

    if "codex" in enabled and resolved["codex"].exists():
        for p in sorted(resolved["codex"].rglob("*.jsonl")):
            if p.is_file():
                yield DiscoveredSource("codex", p)

    if "cursor" in enabled and resolved["cursor"].exists():
        global_db = resolved["cursor"] / "globalStorage" / "state.vscdb"
        if global_db.is_file():
            yield DiscoveredSource("cursor", global_db)
        ws_dir = resolved["cursor"] / "workspaceStorage"
        if ws_dir.exists():
            for p in sorted(ws_dir.glob("*/state.vscdb")):
                if p.is_file():
                    yield DiscoveredSource("cursor", p)

    if "antigravity" in enabled and resolved["antigravity"].exists():
        for p in sorted(resolved["antigravity"].glob("*/.system_generated/logs/transcript.jsonl")):
            if p.is_file():
                yield DiscoveredSource("antigravity", p)

    if "gemini" in enabled and resolved["gemini"].exists():
        for pattern in ("**/chats/session-*.jsonl", "**/chats/session-*.json"):
            for p in sorted(resolved["gemini"].glob(pattern)):
                if p.is_file():
                    yield DiscoveredSource("gemini", p)

    for cline_agent in ("cline", "roo", "kilo"):
        if cline_agent in enabled and resolved[cline_agent].exists():
            for p in sorted(resolved[cline_agent].glob("*/api_conversation_history.json")):
                if p.is_file():
                    yield DiscoveredSource(cline_agent, p.parent)

    if "copilot" in enabled:
        cp_root = resolved["copilot"]
        if cp_root.exists():
            for p in sorted(cp_root.glob("*.jsonl")):
                if p.is_file():
                    yield DiscoveredSource("copilot", p)
        # Also discover VS Code Copilot Chat workspace sessions
        vscode_ws = resolved["cline"].parent.parent.parent / "workspaceStorage"
        if vscode_ws.exists():
            for p in sorted(vscode_ws.glob("*/chatSessions/*.json")):
                if p.is_file():
                    yield DiscoveredSource("copilot", p)

    if "continue" in enabled and resolved["continue"].exists():
        for p in sorted(resolved["continue"].glob("*.json")):
            if p.is_file() and p.name != "sessions.json":
                yield DiscoveredSource("continue", p)

    if "pi" in enabled and resolved["pi"].exists():
        for p in sorted(resolved["pi"].rglob("sessions/**/*.jsonl")):
            if p.is_file():
                yield DiscoveredSource("pi", p)

    if "hermes" in enabled and resolved["hermes"].is_file():
        yield DiscoveredSource("hermes", resolved["hermes"])

    if "opencode" in enabled and resolved["opencode"].exists():
        for p in sorted(resolved["opencode"].rglob("*.json")):
            if p.is_file():
                yield DiscoveredSource("opencode", p)

    if "goose" in enabled and resolved["goose"].exists():
        goose_p = resolved["goose"]
        if goose_p.is_file():
            yield DiscoveredSource("goose", goose_p)
        else:
            db_file = goose_p / "sessions.db"
            if db_file.is_file():
                yield DiscoveredSource("goose", db_file)
            else:
                # Only fall back to legacy JSONL when SQLite DB is absent (avoids duplicate imports)
                for p in sorted(goose_p.glob("*.jsonl")):
                    if p.is_file():
                        yield DiscoveredSource("goose", p)

    if "crush" in enabled:
        crush_p = resolved["crush"]
        seen_crush: set[Path] = set()
        if crush_p.is_file():
            seen_crush.add(crush_p.resolve())
            yield DiscoveredSource("crush", crush_p)
        elif crush_p.is_dir():
            for p in sorted(crush_p.rglob("crush.db")):
                if p.is_file():
                    rp = p.resolve()
                    if rp not in seen_crush:
                        seen_crush.add(rp)
                        yield DiscoveredSource("crush", p)
        # Also check workspace-local `.crush/crush.db` under cwd when using default home
        if not roots and home is None:
            cwd_crush = Path.cwd() / ".crush" / "crush.db"
            if cwd_crush.is_file() and cwd_crush.resolve() not in seen_crush:
                yield DiscoveredSource("crush", cwd_crush)

    if "aider" in enabled:
        aider_p = resolved["aider"]
        if aider_p.is_file():
            yield DiscoveredSource("aider", aider_p)
        elif aider_p.is_dir():
            for p in sorted(aider_p.rglob(".aider.chat.history.md")):
                if p.is_file():
                    yield DiscoveredSource("aider", p)


def parse_source(source: DiscoveredSource) -> list[Session]:
    """Parse one discovered source into zero, one, or many normalized Sessions."""
    if source.agent == "claude":
        s = parse_claude_session(source.path)
        return [s] if s else []
    if source.agent == "codex":
        s = parse_codex_session(source.path)
        return [s] if s else []
    if source.agent == "cursor":
        return parse_cursor_vscdb(source.path)
    if source.agent == "antigravity":
        s = parse_antigravity_session(source.path)
        return [s] if s else []
    if source.agent == "gemini":
        s = parse_gemini_cli_session(source.path)
        return [s] if s else []
    if source.agent in ("cline", "roo", "kilo"):
        s = parse_cline_task(source.path, agent_name=source.agent)
        return [s] if s else []
    if source.agent == "copilot":
        s = parse_copilot_session(source.path)
        return [s] if s else []
    if source.agent == "continue":
        s = parse_continue_session(source.path)
        return [s] if s else []
    if source.agent == "pi":
        s = parse_pi_session(source.path)
        return [s] if s else []
    if source.agent == "hermes":
        return parse_hermes_db(source.path)
    if source.agent == "opencode":
        s = parse_opencode_session(source.path)
        return [s] if s else []
    if source.agent == "goose":
        return parse_goose_source(source.path)
    if source.agent == "crush":
        return parse_crush_db(source.path)
    if source.agent == "aider":
        return parse_aider_history(source.path)
    return []


__all__ = [
    "SUPPORTED_AGENTS",
    "DiscoveredSource",
    "default_agent_roots",
    "discover_sources",
    "parse_source",
]
