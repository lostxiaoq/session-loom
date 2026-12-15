"""Safe, reversible, non-destructive Git hook automation (`session-loom hook`)."""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path
from typing import Any

MARKER_START = "# >>> session-loom >>>"
MARKER_END = "# <<< session-loom <<<"
_BLOCK_RE = re.compile(
    rf"{re.escape(MARKER_START)}[\s\S]*?{re.escape(MARKER_END)}",
    re.MULTILINE,
)


def resolve_hooks_dir(repo_dir: Path | None = None) -> Path | None:
    """Resolve the active Git hooks directory (handles worktrees and core.hooksPath)."""
    cwd = str(repo_dir) if repo_dir is not None else None
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--git-path", "hooks"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    raw = proc.stdout.strip()
    if not raw:
        return None
    p = Path(raw)
    if not p.is_absolute():
        base = repo_dir if repo_dir is not None else Path.cwd()
        p = (base / p).resolve()
    return p


def _resolve_cli_invoker() -> str:
    if shutil.which("session-loom"):
        return "session-loom"
    if shutil.which("sloom"):
        return "sloom"
    return "python3 -m session_loom"


def _post_commit_snippet(cli_cmd: str) -> str:
    return "\n".join(
        [
            MARKER_START,
            "# Auto-archive local AI coding sessions in the background (non-blocking).",
            f"if command -v {cli_cmd.split()[0]} >/dev/null 2>&1; then",
            f"  ({cli_cmd} archive >/dev/null 2>&1 &)",
            "fi",
            MARKER_END,
        ]
    )


def _prepare_commit_msg_snippet() -> str:
    return "\n".join(
        [
            MARKER_START,
            '# Add a commented session-loom reminder on interactive commits (never committed).',
            'if [ -z "${2:-}" ] && [ -w "$1" ]; then',
            '  printf "\\n# session-loom: run `session-loom pr-notes` to attach AI Context & Why to your PR\\n" >> "$1"',
            "fi",
            MARKER_END,
        ]
    )


def _ensure_executable(path: Path) -> None:
    try:
        mode = path.stat().st_mode
        path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass


def _install_one(hook_path: Path, snippet: str, *, dry_run: bool) -> dict[str, Any]:
    existing = hook_path.read_text(encoding="utf-8") if hook_path.exists() else ""
    if MARKER_START in existing and MARKER_END in existing:
        updated = _BLOCK_RE.sub(lambda _: snippet, existing)
        status = "already_installed" if updated == existing else "updated"
    else:
        if not existing.strip():
            updated = f"#!/bin/sh\n\n{snippet}\n"
        else:
            sep = "\n" if existing.endswith("\n") else "\n\n"
            updated = f"{existing}{sep}{snippet}\n"
        status = "installed"

    if not dry_run and status in ("installed", "updated"):
        hook_path.parent.mkdir(parents=True, exist_ok=True)
        if hook_path.exists():
            bak = hook_path.with_name(hook_path.name + ".session-loom.bak")
            if not bak.exists():
                shutil.copy2(hook_path, bak)
        hook_path.write_text(updated, encoding="utf-8")
        _ensure_executable(hook_path)

    return {
        "hook": hook_path.name,
        "path": str(hook_path),
        "status": f"would_{status}" if dry_run and status != "already_installed" else status,
    }


def _uninstall_one(hook_path: Path) -> dict[str, Any]:
    if not hook_path.exists():
        return {"hook": hook_path.name, "path": str(hook_path), "status": "not_installed"}
    existing = hook_path.read_text(encoding="utf-8")
    if MARKER_START not in existing:
        return {"hook": hook_path.name, "path": str(hook_path), "status": "not_installed"}

    cleaned = _BLOCK_RE.sub("", existing).strip()
    remaining_lines = [ln for ln in cleaned.splitlines() if ln.strip() and not ln.startswith("#!")]
    if not remaining_lines:
        hook_path.unlink()
        return {"hook": hook_path.name, "path": str(hook_path), "status": "removed_file"}

    hook_path.write_text(cleaned + "\n", encoding="utf-8")
    _ensure_executable(hook_path)
    return {"hook": hook_path.name, "path": str(hook_path), "status": "removed_block"}


def git_hooks_status(repo_dir: Path | None = None) -> dict[str, Any]:
    hooks_dir = resolve_hooks_dir(repo_dir)
    if hooks_dir is None:
        return {"in_git_repo": False, "hooks_dir": "", "hooks": []}
    results: list[dict[str, Any]] = []
    for name in ("post-commit", "prepare-commit-msg"):
        hp = hooks_dir / name
        installed = False
        executable = False
        if hp.exists():
            txt = hp.read_text(encoding="utf-8", errors="replace")
            installed = MARKER_START in txt and MARKER_END in txt
            executable = os.access(hp, os.X_OK)
        results.append(
            {
                "hook": name,
                "path": str(hp),
                "installed": installed,
                "exists": hp.exists(),
                "executable": executable,
            }
        )
    return {"in_git_repo": True, "hooks_dir": str(hooks_dir), "hooks": results}


def install_git_hooks(
    repo_dir: Path | None = None,
    *,
    post_commit: bool = True,
    prepare_commit_msg: bool = False,
    dry_run: bool = False,
    cli_cmd: str | None = None,
) -> dict[str, Any]:
    hooks_dir = resolve_hooks_dir(repo_dir)
    if hooks_dir is None:
        return {"in_git_repo": False, "hooks_dir": "", "results": []}
    cmd = cli_cmd or _resolve_cli_invoker()
    results: list[dict[str, Any]] = []
    if post_commit:
        results.append(
            _install_one(hooks_dir / "post-commit", _post_commit_snippet(cmd), dry_run=dry_run)
        )
    if prepare_commit_msg:
        results.append(
            _install_one(
                hooks_dir / "prepare-commit-msg", _prepare_commit_msg_snippet(), dry_run=dry_run
            )
        )
    return {"in_git_repo": True, "hooks_dir": str(hooks_dir), "dry_run": dry_run, "results": results}


def uninstall_git_hooks(repo_dir: Path | None = None) -> dict[str, Any]:
    hooks_dir = resolve_hooks_dir(repo_dir)
    if hooks_dir is None:
        return {"in_git_repo": False, "hooks_dir": "", "results": []}
    results = [
        _uninstall_one(hooks_dir / "post-commit"),
        _uninstall_one(hooks_dir / "prepare-commit-msg"),
    ]
    return {"in_git_repo": True, "hooks_dir": str(hooks_dir), "results": results}
