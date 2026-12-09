"""Safe 1-command MCP auto-configuration for Claude Code, Cursor, Codex, Gemini CLI & Antigravity."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

MCP_SERVER_NAME = "session-loom"


def resolve_mcp_command() -> tuple[str, list[str]]:
    """Choose the cleanest local launch command for `session-loom mcp`."""
    sloom = shutil.which("session-loom")
    if sloom:
        return sloom, ["mcp"]
    uvx = shutil.which("uvx")
    if uvx:
        return "uvx", [
            "--from",
            "git+https://github.com/lostxiaoq/session-loom.git",
            "session-loom",
            "mcp",
        ]
    return "python3", ["-m", "session_loom", "mcp"]


def client_targets(home: Path | None = None) -> dict[str, dict[str, Any]]:
    """Return MCP config file paths and formats for major coding agent clients."""
    h = home or Path.home()
    return {
        "claude": {
            "label": "Claude Code",
            "path": h / ".claude.json",
            "detect_dir": h / ".claude",
            "format": "json",
            "top_key": "mcpServers",
        },
        "cursor": {
            "label": "Cursor",
            "path": h / ".cursor" / "mcp.json",
            "detect_dir": h / ".cursor",
            "format": "json",
            "top_key": "mcpServers",
        },
        "gemini": {
            "label": "Gemini CLI",
            "path": h / ".gemini" / "settings.json",
            "detect_dir": h / ".gemini",
            "format": "json",
            "top_key": "mcpServers",
        },
        "antigravity": {
            "label": "Antigravity",
            "path": h / ".gemini" / "antigravity" / "mcp_config.json",
            "detect_dir": h / ".gemini" / "antigravity",
            "format": "json",
            "top_key": "mcpServers",
        },
        "codex": {
            "label": "OpenAI Codex CLI",
            "path": h / ".codex" / "config.toml",
            "detect_dir": h / ".codex",
            "format": "toml",
            "top_key": "mcp_servers",
        },
    }


def _already_configured_json(path: Path, top_key: str) -> bool:
    if not path.exists():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(data, dict) and isinstance(data.get(top_key), dict) and MCP_SERVER_NAME in data[top_key]
    except (OSError, json.JSONDecodeError):
        return False


def _already_configured_toml(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        txt = path.read_text(encoding="utf-8")
        return f'[mcp_servers."{MCP_SERVER_NAME}"]' in txt or f"[mcp_servers.{MCP_SERVER_NAME}]" in txt
    except OSError:
        return False


def _apply_json_config(path: Path, top_key: str, command: str, args: list[str]) -> str:
    data: dict[str, Any] = {}
    if path.exists():
        raw = path.read_text(encoding="utf-8").strip()
        if raw:
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise ValueError(f"{path} must contain a JSON object at top level")
            data = parsed
        bak = path.with_suffix(path.suffix + ".session-loom.bak")
        shutil.copy2(path, bak)

    servers = data.setdefault(top_key, {})
    if not isinstance(servers, dict):
        raise ValueError(f"{top_key} in {path} is not a JSON object")
    servers[MCP_SERVER_NAME] = {"command": command, "args": args}

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return "configured"


def _apply_toml_config(path: Path, command: str, args: list[str]) -> str:
    existing = ""
    if path.exists():
        existing = path.read_text(encoding="utf-8")
        if _already_configured_toml(path):
            return "already_configured"
        bak = path.with_suffix(path.suffix + ".session-loom.bak")
        shutil.copy2(path, bak)

    args_toml = ", ".join(json.dumps(a) for a in args)
    block = (
        f'\n[mcp_servers."{MCP_SERVER_NAME}"]\n'
        f"command = {json.dumps(command)}\n"
        f"args = [{args_toml}]\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    sep = "" if (not existing or existing.endswith("\n")) else "\n"
    path.write_text(existing + sep + block, encoding="utf-8")
    return "configured"


def setup_mcp_clients(
    *,
    clients: list[str] | None = None,
    apply: bool = False,
    home: Path | None = None,
    command_override: tuple[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Inspect or safely configure `session-loom mcp` across local coding agent clients."""
    targets = client_targets(home)
    cmd, args = command_override or resolve_mcp_command()

    if clients and "all" not in clients:
        chosen = [c for c in clients if c in targets]
    else:
        # Auto-select detected clients (or default to claude + cursor if none detected)
        detected = [k for k, v in targets.items() if v["detect_dir"].exists() or v["path"].exists()]
        chosen = detected or ["claude", "cursor"]

    results: list[dict[str, Any]] = []
    for key in chosen:
        meta = targets[key]
        cfg_path: Path = meta["path"]
        detected = meta["detect_dir"].exists() or cfg_path.exists()
        configured = (
            _already_configured_toml(cfg_path)
            if meta["format"] == "toml"
            else _already_configured_json(cfg_path, meta["top_key"])
        )
        status = "already_configured" if configured else ("would_configure" if not apply else "pending")
        if apply and not configured:
            if meta["format"] == "toml":
                status = _apply_toml_config(cfg_path, cmd, args)
            else:
                status = _apply_json_config(cfg_path, meta["top_key"], cmd, args)

        results.append(
            {
                "client": key,
                "label": meta["label"],
                "path": str(cfg_path),
                "detected": detected,
                "status": status,
            }
        )

    return {
        "apply": apply,
        "command": cmd,
        "args": args,
        "results": results,
    }


def format_setup_mcp_text(report: dict[str, Any]) -> str:
    mode = "APPLIED" if report["apply"] else "DRY-RUN (pass --apply to write safely with .bak backups)"
    lines = [
        f"session-loom setup-mcp  [{mode}]",
        f"Server command: {report['command']} {' '.join(report['args'])}",
        "",
    ]
    for r in report["results"]:
        icon = "✓" if r["status"] in ("configured", "already_configured") else "·"
        lines.append(f"  {icon} {r['label']:18s}  [{r['status']:18s}]  {r['path']}")
    if not report["apply"]:
        lines.extend(
            [
                "",
                "Run `session-loom setup-mcp --apply` to register session-loom in the detected clients above.",
            ]
        )
    return "\n".join(lines)
