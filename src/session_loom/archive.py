"""Permanent local session vault & Claude Code 30-day silent-deletion guard."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .store import SessionStore


def default_vault_dir() -> Path:
    env = os.environ.get("SESSION_LOOM_VAULT")
    if env:
        return Path(env).expanduser()
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg else Path(os.path.expanduser("~")) / ".local" / "share"
    return base / "session-loom" / "vault"


@dataclass(slots=True)
class RetentionAudit:
    claude_settings_path: str
    cleanup_period_days: int | None
    effective_days: int
    at_risk_default_30d: bool
    claude_sessions_total: int
    sessions_expiring_within_7d: int
    oldest_claude_age_days: float
    vault_archived_count: int
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def audit_claude_retention(
    store: SessionStore,
    *,
    home: Path | None = None,
    vault_dir: Path | None = None,
    now: float | None = None,
) -> RetentionAudit:
    """Inspect Claude Code's cleanupPeriodDays setting and detect transcripts nearing 30d purge."""
    base = home or Path(os.path.expanduser("~"))
    settings_path = base / ".claude" / "settings.json"
    cleanup_days: int | None = None

    if settings_path.is_file():
        try:
            doc = json.loads(settings_path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(doc, dict) and doc.get("cleanupPeriodDays") is not None:
                cleanup_days = int(doc["cleanupPeriodDays"])
        except (OSError, ValueError, TypeError):
            cleanup_days = None

    effective = cleanup_days if cleanup_days is not None else 30
    at_risk = cleanup_days is None or cleanup_days <= 30

    ts_now = now if now is not None else time.time()
    rows = store._conn.execute(
        "SELECT id, file_mtime FROM sessions WHERE agent = 'claude'"
    ).fetchall()

    expiring_soon = 0
    oldest_age = 0.0
    for r in rows:
        mtime = float(r["file_mtime"] or 0.0)
        if mtime <= 0:
            continue
        age_days = max(0.0, (ts_now - mtime) / 86400.0)
        oldest_age = max(oldest_age, age_days)
        if at_risk and age_days >= max(0.0, effective - 7):
            expiring_soon += 1

    vdir = vault_dir or default_vault_dir()
    vault_count = len(list(vdir.rglob("*.json"))) if vdir.exists() else 0

    if not at_risk:
        rec = f"Claude Code retention is set to {effective} days. Run `session-loom archive` periodically to keep a portable cross-agent backup."
    elif expiring_soon > 0:
        rec = (
            f"URGENT: {expiring_soon} Claude Code transcript(s) are within 7 days of silent 30-day "
            "deletion! Run `session-loom archive` now and set `\"cleanupPeriodDays\": 3650` in ~/.claude/settings.json (or run `session-loom guard --fix`)."
        )
    else:
        rec = (
            "Claude Code defaults to silently deleting local transcripts after 30 days. "
            "Set `\"cleanupPeriodDays\": 3650` via `session-loom guard --fix` and run `session-loom archive`."
        )

    return RetentionAudit(
        claude_settings_path=str(settings_path),
        cleanup_period_days=cleanup_days,
        effective_days=effective,
        at_risk_default_30d=at_risk,
        claude_sessions_total=len(rows),
        sessions_expiring_within_7d=expiring_soon,
        oldest_claude_age_days=round(oldest_age, 1),
        vault_archived_count=vault_count,
        recommendation=rec,
    )


def apply_claude_retention_fix(
    *,
    home: Path | None = None,
    days: int = 3650,
) -> Path:
    """Safely set `cleanupPeriodDays` in ~/.claude/settings.json without clobbering other keys."""
    base = home or Path(os.path.expanduser("~"))
    settings_path = base / ".claude" / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)

    doc: dict[str, Any] = {}
    if settings_path.is_file():
        try:
            parsed = json.loads(settings_path.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                doc = parsed
        except (OSError, json.JSONDecodeError):
            doc = {}

    doc["cleanupPeriodDays"] = int(days)
    settings_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return settings_path


def archive_sessions(
    store: SessionStore,
    *,
    vault_dir: Path | None = None,
    agent: str | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Snapshot all indexed sessions into a permanent local JSON vault immune to tool purges."""
    vdir = vault_dir or default_vault_dir()
    vdir.mkdir(parents=True, exist_ok=True)

    summaries = store.list_sessions(agent=agent, project=project, limit=10_000)
    archived_new = 0
    updated = 0
    unchanged = 0

    for item in summaries:
        sess = store.get_session(item["id"])
        if sess is None:
            continue
        year = (sess.updated_at or sess.started_at or "unknown")[:4]
        if not year.isdigit():
            year = "unknown"
        safe_id = sess.id.replace(":", "__").replace("/", "_")
        target = vdir / sess.agent / year / f"{safe_id}.json"
        target.parent.mkdir(parents=True, exist_ok=True)

        payload = sess.to_dict()
        serialized = json.dumps(payload, indent=2, ensure_ascii=False)

        if target.exists():
            try:
                if target.read_text(encoding="utf-8") == serialized:
                    unchanged += 1
                    continue
            except OSError:
                pass
            target.write_text(serialized, encoding="utf-8")
            updated += 1
        else:
            target.write_text(serialized, encoding="utf-8")
            archived_new += 1

    return {
        "vault_dir": str(vdir),
        "archived_new": archived_new,
        "updated": updated,
        "unchanged": unchanged,
        "total_processed": len(summaries),
    }
