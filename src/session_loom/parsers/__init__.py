"""Auto-discovery and dispatch across all supported local AI coding agents."""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from ..models import Session
from .claude import parse_claude_session
from .codex import parse_codex_session
from .others import (
    parse_antigravity_session,
    parse_gemini_cli_session,
    parse_hermes_db,
    parse_opencode_session,
    parse_pi_session,
)

SUPPORTED_AGENTS = ("claude", "codex", "antigravity", "gemini", "pi", "hermes", "opencode")


@dataclass(slots=True)
class DiscoveredSource:
    agent: str
    path: Path


def default_agent_roots(home: Path | None = None) -> dict[str, Path]:
    base = home or Path(os.path.expanduser("~"))
    return {
        "claude": base / ".claude" / "projects",
        "codex": base / ".codex" / "sessions",
        "antigravity": base / ".gemini" / "antigravity" / "brain",
        "gemini": base / ".gemini" / "tmp",
        "pi": base / ".pi",
        "hermes": base / ".hermes" / "state.db",
        "opencode": base / ".local" / "share" / "opencode" / "storage" / "session",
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

    if "antigravity" in enabled and resolved["antigravity"].exists():
        for p in sorted(resolved["antigravity"].glob("*/.system_generated/logs/transcript.jsonl")):
            if p.is_file():
                yield DiscoveredSource("antigravity", p)

    if "gemini" in enabled and resolved["gemini"].exists():
        for pattern in ("**/chats/session-*.jsonl", "**/chats/session-*.json"):
            for p in sorted(resolved["gemini"].glob(pattern)):
                if p.is_file():
                    yield DiscoveredSource("gemini", p)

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


def parse_source(source: DiscoveredSource) -> list[Session]:
    """Parse one discovered source into zero, one, or many normalized Sessions."""
    if source.agent == "claude":
        s = parse_claude_session(source.path)
        return [s] if s else []
    if source.agent == "codex":
        s = parse_codex_session(source.path)
        return [s] if s else []
    if source.agent == "antigravity":
        s = parse_antigravity_session(source.path)
        return [s] if s else []
    if source.agent == "gemini":
        s = parse_gemini_cli_session(source.path)
        return [s] if s else []
    if source.agent == "pi":
        s = parse_pi_session(source.path)
        return [s] if s else []
    if source.agent == "hermes":
        return parse_hermes_db(source.path)
    if source.agent == "opencode":
        s = parse_opencode_session(source.path)
        return [s] if s else []
    return []


__all__ = [
    "SUPPORTED_AGENTS",
    "DiscoveredSource",
    "default_agent_roots",
    "discover_sources",
    "parse_source",
]
