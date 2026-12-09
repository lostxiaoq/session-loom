"""Generate ready-to-paste GitHub PR 'AI Context & Why' notes from local multi-agent sessions."""

from __future__ import annotations

import json
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from .redactor import redact_str
from .store import SessionStore

_VERIFY_CMD_HINTS = (
    "pytest",
    "vitest",
    "jest",
    "bun test",
    "npm test",
    "pnpm test",
    "yarn test",
    "cargo test",
    "go test",
    "ruff",
    "eslint",
    "mypy",
    "pyright",
    "tsc",
    "prettier",
    "build",
    "lint",
    "check",
)


def _run_git(args: list[str], cwd: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def detect_git_context(cwd: Path | None = None, base: str | None = None) -> dict[str, Any]:
    """Detect current git branch, repo name, and changed files (committed vs base + working tree)."""
    root_dir = cwd or Path.cwd()
    top = _run_git(["rev-parse", "--show-toplevel"], root_dir)
    if not top:
        return {"in_git_repo": False, "repo": root_dir.name, "branch": "", "files": []}

    repo_path = Path(top)
    branch = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], repo_path)

    # Determine comparison base branch if not explicitly given
    diff_base = base
    if not diff_base:
        for cand in ("origin/main", "origin/master", "main", "master"):
            if cand != branch and _run_git(["rev-parse", "--verify", "--quiet", cand], repo_path):
                diff_base = cand
                break

    changed: list[str] = []
    seen: set[str] = set()

    def _add_lines(raw: str) -> None:
        for line in raw.splitlines():
            f = line.strip()
            if f and f not in seen:
                seen.add(f)
                changed.append(f)

    if diff_base:
        _add_lines(_run_git(["diff", "--name-only", f"{diff_base}...HEAD"], repo_path))
    _add_lines(_run_git(["diff", "--name-only", "--cached"], repo_path))
    _add_lines(_run_git(["diff", "--name-only"], repo_path))

    return {
        "in_git_repo": True,
        "repo": repo_path.name,
        "branch": branch,
        "base": diff_base or "",
        "files": changed,
    }


def _file_matches(candidate: str, targets: list[str]) -> str | None:
    cand_norm = candidate.replace("\\", "/").lstrip("./")
    for t in targets:
        t_norm = t.replace("\\", "/").lstrip("./")
        if not t_norm:
            continue
        if cand_norm == t_norm or cand_norm.endswith("/" + t_norm) or t_norm.endswith("/" + cand_norm):
            return t
    return None


def _is_verification_cmd(cmd: str) -> bool:
    low = cmd.lower()
    return any(h in low for h in _VERIFY_CMD_HINTS)


def generate_pr_notes(
    store: SessionStore,
    *,
    files: list[str] | None = None,
    branch: str | None = None,
    project: str | None = None,
    max_sessions: int = 12,
    collapsible: bool = False,
) -> dict[str, Any]:
    """Synthesize an auto-redacted GitHub PR 'AI Context & Why' summary across all coding agents."""
    target_files = [f.strip() for f in (files or []) if f.strip()]
    target_branch = (branch or "").strip()
    target_project = (project or "").strip().lower()

    rows = store._conn.execute(
        "SELECT id, agent, title, project, git_branch, updated_at, files_edited_json, files_read_json "
        "FROM sessions ORDER BY updated_at DESC LIMIT 600"
    ).fetchall()

    matched_meta: list[tuple[int, dict[str, Any], list[str]]] = []
    for r in rows:
        edited = json.loads(r["files_edited_json"] or "[]")
        read = json.loads(r["files_read_json"] or "[]")
        proj = str(r["project"] or "").lower()
        s_branch = str(r["git_branch"] or "").strip()

        if target_project and target_project not in proj:
            continue

        file_hits: list[str] = []
        score = 0
        if target_files:
            for f in edited:
                hit = _file_matches(str(f), target_files)
                if hit and hit not in file_hits:
                    file_hits.append(hit)
                    score += 3
            for f in read:
                hit = _file_matches(str(f), target_files)
                if hit and hit not in file_hits:
                    file_hits.append(hit)
                    score += 1

        if target_branch and s_branch == target_branch:
            score += 4

        if not target_files and not target_branch and target_project:
            # Fallback to project-scoped recent sessions
            score = 1
        if score > 0:
            matched_meta.append((score, dict(r), file_hits))

    # Sort descending by score, then descending by updated_at
    matched_meta.sort(key=lambda item: (item[0], item[1]["updated_at"]), reverse=True)
    selected = matched_meta[:max_sessions]

    agent_counts: Counter[str] = Counter()
    verified_cmds: Counter[str] = Counter()
    pitfall_cmds: Counter[str] = Counter()
    file_rationale: dict[str, list[dict[str, str]]] = {}
    session_summaries: list[dict[str, Any]] = []

    for _, meta, file_hits in selected:
        sess = store.get_session(meta["id"])
        if sess is None:
            continue
        agent_counts[sess.agent] += 1

        why_prompt = ""
        outcome = ""
        for t in sess.turns:
            if t.role == "user" and t.text.strip() and not why_prompt:
                why_prompt = redact_str(t.text.strip().replace("\n", " "))[:200]
            if t.role == "assistant" and t.text.strip():
                outcome = redact_str(t.text.strip().replace("\n", " "))[:200]
            for tc in t.tool_calls:
                if tc.kind == "shell" and tc.command:
                    cmd_clean = redact_str(tc.command.strip().splitlines()[0])[:110]
                    if tc.is_error:
                        pitfall_cmds[cmd_clean] += 1
                    elif _is_verification_cmd(cmd_clean):
                        verified_cmds[cmd_clean] += 1

        session_summaries.append(
            {
                "id": sess.id,
                "agent": sess.agent,
                "title": redact_str(sess.title),
                "branch": sess.git_branch,
                "updated_at": sess.updated_at,
                "matched_files": file_hits,
                "why_prompt": why_prompt,
                "outcome": outcome,
            }
        )
        for fh in file_hits:
            file_rationale.setdefault(fh, []).append(
                {
                    "agent": sess.agent,
                    "title": redact_str(sess.title),
                    "why": why_prompt or redact_str(sess.title),
                }
            )

    # Render Markdown
    md_lines: list[str] = []
    if collapsible:
        md_lines.append("<details>")
        md_lines.append(
            f"<summary><strong>AI Engineering Context &amp; Why</strong> "
            f"({len(session_summaries)} local session{'s' if len(session_summaries) != 1 else ''}, auto-redacted)</summary>\n"
        )
    else:
        md_lines.append("## AI Engineering Context & Why")
        md_lines.append("")

    if not session_summaries:
        md_lines.append(
            "_No matching local coding-agent sessions were found for these files/branch. "
            "Run `session-loom sync` first or pass `--project <name>`._"
        )
    else:
        agents_str = ", ".join(f"`{ag}` ({cnt})" for ag, cnt in agent_counts.most_common())
        scope_parts: list[str] = []
        if target_branch:
            scope_parts.append(f"branch `{redact_str(target_branch)}`")
        if target_files:
            scope_parts.append(f"{len(target_files)} changed file(s)")
        if target_project:
            scope_parts.append(f"project `{redact_str(target_project)}`")
        scope_desc = " · ".join(scope_parts) if scope_parts else "recent sessions"

        md_lines.append(
            f"- **Contributing Agents**: {agents_str} across **{len(session_summaries)}** session(s) ({scope_desc})"
        )
        md_lines.append("")

        if file_rationale:
            md_lines.append("### Why These Files Changed")
            md_lines.append("| File | Agent(s) | Original Intent / Context |")
            md_lines.append("| :--- | :--- | :--- |")
            for fpath in sorted(file_rationale.keys())[:15]:
                entries = file_rationale[fpath]
                ags = ", ".join(sorted({e["agent"] for e in entries}))
                why_txt = entries[0]["why"].replace("|", "\\|")
                md_lines.append(f"| `{redact_str(fpath)}` | {ags} | {why_txt} |")
            md_lines.append("")

        md_lines.append("### Session Timeline")
        for s in session_summaries[:8]:
            day = (s["updated_at"] or "")[:10]
            md_lines.append(f"- **[{s['agent']}]** {s['title']} ({day})")
            if s["outcome"]:
                md_lines.append(f"  - Outcome: {s['outcome']}")
        md_lines.append("")

        if verified_cmds:
            md_lines.append("### Verified Commands Run")
            for cmd, cnt in verified_cmds.most_common(6):
                suffix = f" *(x{cnt})*" if cnt > 1 else ""
                md_lines.append(f"- `{cmd}`{suffix}")
            md_lines.append("")

        if pitfall_cmds:
            md_lines.append("### Pitfalls Encountered & Resolved")
            for cmd, cnt in pitfall_cmds.most_common(5):
                md_lines.append(f"- `{cmd}` *(failed {cnt}x before resolution)*")
            md_lines.append("")

        md_lines.append(
            "_Generated locally with [session-loom](https://github.com/lostxiaoq/session-loom) "
            "— zero cloud uploads, secrets auto-redacted._"
        )

    if collapsible:
        md_lines.append("\n</details>")

    return {
        "matched_sessions": len(session_summaries),
        "agents": dict(agent_counts),
        "files_covered": sorted(file_rationale.keys()),
        "verified_commands": [c for c, _ in verified_cmds.most_common(6)],
        "pitfalls": [c for c, _ in pitfall_cmds.most_common(5)],
        "markdown": "\n".join(md_lines),
    }
