"""Local cross-agent transcript secret-leak scanner (`session-loom audit`)."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .redactor import redact_str, scan_secrets
from .store import SessionStore, _parse_since_cutoff


def audit_secrets(
    store: SessionStore,
    *,
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Scan indexed local transcripts across all 16 agents for plaintext credentials.

    Raw secret values are NEVER returned — only rule names and strictly masked previews.
    """
    clauses: list[str] = []
    params: list[Any] = []
    if agent:
        clauses.append("s.agent = ?")
        params.append(agent)
    if project:
        clauses.append("LOWER(s.project) LIKE ?")
        params.append(f"%{project.lower()}%")
    cutoff = _parse_since_cutoff(since)
    if cutoff:
        clauses.append("s.updated_at >= ?")
        params.append(cutoff)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    sess_count = int(
        store._conn.execute(f"SELECT COUNT(*) FROM sessions s {where}", params).fetchone()[0]
    )

    sql = f"""
        SELECT
            s.id AS session_id,
            s.agent,
            s.project,
            s.title,
            s.source_path,
            s.updated_at,
            t.turn_index,
            t.role,
            t.text,
            t.thinking,
            t.tool_calls_json
        FROM turns t
        JOIN sessions s ON s.id = t.session_id
        {where}
        ORDER BY s.updated_at DESC, t.turn_index ASC
    """
    rows = store._conn.execute(sql, params).fetchall()

    by_kind: Counter[str] = Counter()
    by_agent: Counter[str] = Counter()
    affected_sessions: set[str] = set()
    findings: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, int, str, str]] = set()
    total_findings = 0

    for r in rows:
        blob = "\n".join(
            part
            for part in (
                str(r["text"] or ""),
                str(r["thinking"] or ""),
                str(r["tool_calls_json"] or ""),
            )
            if part
        )
        matches = scan_secrets(blob)
        if not matches:
            continue
        sid = str(r["session_id"])
        tidx = int(r["turn_index"])
        ag = str(r["agent"])
        for m in matches:
            dedup_key = (sid, tidx, m["kind"], m["masked"])
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            total_findings += 1
            affected_sessions.add(sid)
            by_kind[m["kind"]] += 1
            by_agent[ag] += 1
            if len(findings) < limit:
                findings.append(
                    {
                        "session_id": sid,
                        "agent": ag,
                        "project": str(r["project"] or ""),
                        "title": redact_str(str(r["title"] or ""), anonymize_home=True),
                        "turn_index": tidx,
                        "role": str(r["role"] or ""),
                        "kind": m["kind"],
                        "masked": m["masked"],
                        "source_path": redact_str(str(r["source_path"] or ""), anonymize_home=True),
                        "updated_at": str(r["updated_at"] or ""),
                    }
                )

    return {
        "sessions_scanned": sess_count,
        "sessions_with_secrets": len(affected_sessions),
        "total_findings": total_findings,
        "by_kind": [{"kind": k, "count": c} for k, c in by_kind.most_common()],
        "by_agent": [{"agent": a, "count": c} for a, c in by_agent.most_common()],
        "findings": findings,
    }


def format_audit_text(report: dict[str, Any]) -> str:
    """Format local secret-leak audit findings for terminal output (never prints raw secrets)."""
    total = int(report.get("total_findings") or 0)
    scanned = int(report.get("sessions_scanned") or 0)
    affected = int(report.get("sessions_with_secrets") or 0)
    lines = [
        f"session-loom secret audit — scanned {scanned} session(s): "
        f"{total} finding(s) in {affected} session(s)",
    ]
    if total == 0:
        lines.append("  Clean: no plaintext credentials matched across indexed transcripts.")
        return "\n".join(lines)

    kind_summary = ", ".join(f"{k['kind']}={k['count']}" for k in report.get("by_kind") or [])
    lines.append(f"  Kinds: {kind_summary}")
    lines.append("")
    for f in report.get("findings") or []:
        lines.append(
            f"  [{f['kind']:<15s}] {f['agent']:<11s} {f['project'][:18]:<18s} "
            f"turn #{int(f['turn_index']) + 1:<3d}  {f['masked']}  ({f['session_id'][:24]})"
        )
    lines.append("")
    lines.append(
        "  Tip: all session-loom handoffs, PR notes, blame, prompts, MCP responses & exports "
        "auto-redact these credentials. Rotate any live keys found in raw local transcripts."
    )
    return "\n".join(lines)
