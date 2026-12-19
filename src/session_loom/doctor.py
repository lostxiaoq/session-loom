"""Environment self-diagnostics (`session-loom doctor`) across all 16 coding agents."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .archive import audit_claude_retention, default_vault_dir
from .parsers import SUPPORTED_AGENTS, default_agent_roots, discover_sources
from .store import SessionStore


def _fmt_bytes(size: int) -> str:
    val = float(max(0, size))
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024.0 or unit == "GB":
            return f"{int(val)} B" if unit == "B" else f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{val:.1f} GB"


def run_doctor(
    store: SessionStore,
    *,
    home: Path | None = None,
    vault_dir: Path | None = None,
    vacuum: bool = False,
) -> dict[str, Any]:
    """Inspect all 16 supported agent paths, index DB health, vault count, and retention risk."""
    compact_info: dict[str, int] | None = store.compact() if vacuum else None
    roots = default_agent_roots(home)
    discovered_by_agent: dict[str, int] = {a: 0 for a in SUPPORTED_AGENTS}
    for src in discover_sources(home=home):
        discovered_by_agent[src.agent] = discovered_by_agent.get(src.agent, 0) + 1

    indexed_rows = store._conn.execute(
        "SELECT agent, COUNT(*) AS cnt FROM sessions GROUP BY agent"
    ).fetchall()
    indexed_by_agent = {str(r["agent"]): int(r["cnt"]) for r in indexed_rows}

    agents_report = []
    for ag in SUPPORTED_AGENTS:
        root = roots[ag]
        agents_report.append(
            {
                "agent": ag,
                "path": str(root),
                "exists": root.exists(),
                "sources_found": discovered_by_agent.get(ag, 0),
                "sessions_indexed": indexed_by_agent.get(ag, 0),
            }
        )

    guard = audit_claude_retention(store, home=home, vault_dir=vault_dir)
    db_size = store.db_path.stat().st_size if store.db_path.exists() else 0
    vdir = vault_dir or default_vault_dir()

    return {
        "version": __version__,
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "db_path": str(store.db_path),
        "db_size_bytes": db_size,
        "compaction": compact_info,
        "vault_dir": str(vdir),
        "vault_archived_count": guard.vault_archived_count,
        "detected_agents": [a["agent"] for a in agents_report if a["sources_found"] > 0],
        "agents": agents_report,
        "claude_retention": guard.to_dict(),
    }


def format_doctor_text(report: dict[str, Any]) -> str:
    home = os.path.expanduser("~")
    short = lambda p: p.replace(home, "~", 1) if home and p.startswith(home) else p  # noqa: E731

    lines = [
        f"session-loom doctor  v{report['version']}  (Python {report['python']} on {report['platform']})",
        f"Index DB: {short(report['db_path'])} ({_fmt_bytes(report['db_size_bytes'])})",
    ]
    comp = report.get("compaction")
    if isinstance(comp, dict):
        lines.append(
            f"Compacted: {_fmt_bytes(comp['before_bytes'])} -> {_fmt_bytes(comp['after_bytes'])} "
            f"(reclaimed {_fmt_bytes(comp['reclaimed_bytes'])})"
        )
    lines.extend(
        [
            f"Vault:    {short(report['vault_dir'])} ({report['vault_archived_count']} archived session(s))",
            "",
            "Detected Coding Agents:",
        ]
    )
    for a in report["agents"]:
        mark = "✓" if a["sources_found"] > 0 else "·"
        lines.append(
            f"  {mark} {a['agent']:12s}  sources={a['sources_found']:3d}  "
            f"indexed={a['sessions_indexed']:3d}  {short(a['path'])}"
        )

    g = report["claude_retention"]
    status = "AT RISK (30-day default purge!)" if g["at_risk_default_30d"] else f"PROTECTED ({g['effective_days']}d)"
    lines.extend(
        [
            "",
            f"Claude Code Retention Shield: {status}",
            f"  {g['recommendation']}",
        ]
    )
    return "\n".join(lines)
