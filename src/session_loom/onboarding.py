"""Zero-friction 1-command local onboarding (`session-loom init`).

Safely audits (dry-run by default) or applies (`--apply`) the full local protection
and memory setup across all 16 AI coding agents:
  1. Incremental index sync across detected local agents
  2. Claude Code 30-day silent purge shield (`cleanupPeriodDays = 3650`)
  3. Permanent local vault archive (`~/.local/share/session-loom/vault`)
  4. Automatic 17-tool stdio MCP server registration (with `.bak` backups)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .archive import (
    apply_claude_retention_fix,
    archive_sessions,
    audit_claude_retention,
    default_vault_dir,
)
from .parsers import discover_sources
from .setup_mcp import setup_mcp_clients
from .store import SessionStore


def run_init(
    store: SessionStore,
    *,
    apply: bool = False,
    sync: bool = True,
    fix_guard: bool = True,
    archive: bool = True,
    setup_mcp: bool = True,
    retention_days: int = 3650,
    home: Path | None = None,
    vault_dir: Path | None = None,
    command_override: tuple[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Run safe dry-run preview or apply full local onboarding across all 16 agents."""
    sources = list(discover_sources(home=home))
    detected_agents = sorted({src.agent for src in sources})

    # 1. Index sync
    if sync and apply:
        sync_rep = store.sync(home=home)
        sync_info: dict[str, Any] = {
            "status": "synced",
            "scanned_sources": sync_rep.scanned_sources,
            "indexed_sessions": sync_rep.indexed_sessions,
            "skipped_unchanged": sync_rep.skipped_unchanged,
            "total_sessions": sync_rep.total_sessions,
        }
    else:
        total_indexed = int(store._conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0])
        sync_info = {
            "status": "would_sync" if sync else "skipped",
            "scanned_sources": len(sources),
            "indexed_sessions": 0,
            "skipped_unchanged": 0,
            "total_sessions": total_indexed,
        }

    # 2. Claude Code 30-day silent purge shield
    vdir = vault_dir or default_vault_dir()
    audit_before = audit_claude_retention(store, home=home, vault_dir=vdir)
    if not fix_guard:
        guard_info: dict[str, Any] = {
            "status": "skipped",
            "at_risk_default_30d": audit_before.at_risk_default_30d,
            "effective_days": audit_before.effective_days,
            "settings_path": audit_before.claude_settings_path,
        }
    elif not audit_before.at_risk_default_30d:
        guard_info = {
            "status": "already_protected",
            "at_risk_default_30d": False,
            "effective_days": audit_before.effective_days,
            "settings_path": audit_before.claude_settings_path,
        }
    elif apply:
        cfg_path = apply_claude_retention_fix(home=home, days=retention_days)
        guard_info = {
            "status": "protected",
            "at_risk_default_30d": False,
            "effective_days": retention_days,
            "settings_path": str(cfg_path),
        }
    else:
        guard_info = {
            "status": "would_protect",
            "at_risk_default_30d": True,
            "effective_days": audit_before.effective_days,
            "target_days": retention_days,
            "sessions_expiring_within_7d": audit_before.sessions_expiring_within_7d,
            "settings_path": audit_before.claude_settings_path,
        }

    # 3. Permanent local vault archive
    if not archive:
        archive_info: dict[str, Any] = {
            "status": "skipped",
            "vault_dir": str(vdir),
            "vault_archived_count": audit_before.vault_archived_count,
        }
    elif apply:
        arch = archive_sessions(store, vault_dir=vdir)
        archive_info = {
            "status": "archived",
            **arch,
        }
    else:
        archive_info = {
            "status": "would_archive",
            "vault_dir": str(vdir),
            "vault_archived_count": audit_before.vault_archived_count,
            "indexed_sessions": sync_info["total_sessions"],
            "discovered_sources": len(sources),
        }

    # 4. 17-tool MCP server registration
    if not setup_mcp:
        mcp_info: dict[str, Any] = {"status": "skipped", "apply": False, "results": []}
    else:
        mcp_rep = setup_mcp_clients(apply=apply, home=home, command_override=command_override)
        configured_now = sum(1 for r in mcp_rep["results"] if r["status"] == "configured")
        already = sum(1 for r in mcp_rep["results"] if r["status"] == "already_configured")
        would = sum(1 for r in mcp_rep["results"] if r["status"] == "would_configure")
        if apply:
            m_status = "configured" if configured_now > 0 else "already_configured"
        else:
            m_status = "would_configure" if would > 0 else "already_configured"
        mcp_info = {
            "status": m_status,
            "configured": configured_now,
            "already_configured": already,
            "would_configure": would,
            **mcp_rep,
        }

    return {
        "apply": apply,
        "detected_agents": detected_agents,
        "detected_source_count": len(sources),
        "sync": sync_info,
        "guard": guard_info,
        "archive": archive_info,
        "mcp": mcp_info,
    }


def format_init_text(report: dict[str, Any]) -> str:
    """Format `session-loom init` checklist output for terminal display."""
    mode = "APPLIED" if report["apply"] else "DRY-RUN (pass --apply to execute safely)"
    agents = ", ".join(report.get("detected_agents") or []) or "(none detected yet)"
    lines = [
        f"session-loom init  [{mode}]",
        f"Detected local agents ({len(report.get('detected_agents') or [])}): {agents} ({report.get('detected_source_count', 0)} source file(s))",
        "",
    ]

    s = report["sync"]
    s_icon = "✓" if s["status"] == "synced" else "·"
    lines.append(
        f"  {s_icon} [1/4 Index Sync]       {s['status']}  "
        f"(sources={s['scanned_sources']}, indexed_total={s['total_sessions']})"
    )

    g = report["guard"]
    g_icon = "✓" if g["status"] in ("protected", "already_protected") else "!"
    lines.append(
        f"  {g_icon} [2/4 30d Purge Shield] {g['status']}  "
        f"(cleanupPeriodDays={g['effective_days']} · {g['settings_path']})"
    )

    a = report["archive"]
    a_icon = "✓" if a["status"] == "archived" else "·"
    if a["status"] == "archived":
        a_detail = (
            f"new={a['archived_new']}, updated={a['updated']}, unchanged={a['unchanged']} · {a['vault_dir']}"
        )
    else:
        a_detail = f"vault_existing={a.get('vault_archived_count', 0)} · {a['vault_dir']}"
    lines.append(f"  {a_icon} [3/4 Permanent Vault]  {a['status']}  ({a_detail})")

    m = report["mcp"]
    m_icon = "✓" if m["status"] in ("configured", "already_configured") else "·"
    m_clients = ", ".join(
        f"{r['client']}:{r['status']}" for r in (m.get("results") or [])
    ) or "none"
    lines.append(f"  {m_icon} [4/4 17-Tool MCP]      {m['status']}  ({m_clients})")

    lines.append("")
    if not report["apply"]:
        lines.append("Run `session-loom init --apply` to sync, protect Claude Code transcripts, archive to vault, and register MCP.")
    else:
        lines.append("All set! Try `session-loom ui` (Web Workbench) or `session-loom top --since 7d` (Terminal Dashboard).")
    return "\n".join(lines)
