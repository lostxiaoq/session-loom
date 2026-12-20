"""Command-line interface for session-loom."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .analytics import compute_analytics, compute_waste_leaderboard, export_sessions_csv
from .archive import apply_claude_retention_fix, archive_sessions, audit_claude_retention
from .audit import audit_secrets, format_audit_text
from .card import generate_card_svg
from .commands import extract_commands, format_commands_markdown
from .compare import compare_sessions, format_comparison_markdown
from .completion import generate_completion
from .diagnostics import diagnose_session
from .digest import build_digest, format_digest
from .distill import blame_file, distill_project_memory
from .doctor import format_doctor_text, run_doctor
from .exporter import (
    export_collection,
    export_json,
    export_markdown,
    export_standalone_html,
    redact_session_payload,
)
from .handoff import generate_handoff
from .hooks import git_hooks_status, install_git_hooks, uninstall_git_hooks
from .mcp_server import McpServer
from .onboarding import format_init_text, run_init
from .parsers import SUPPORTED_AGENTS
from .pr_notes import detect_git_context, generate_pr_notes
from .projects import PROJECT_SORT_CHOICES, format_projects_text, list_project_portfolio
from .prompts import extract_prompts, format_prompts_markdown
from .redactor import redact_str
from .report import build_report_data, render_report_html, render_report_markdown
from .setup_mcp import format_setup_mcp_text, setup_mcp_clients
from .store import SessionStore
from .teleport import build_resume_plan, copy_to_clipboard
from .timeline import build_timeline, format_timeline_text
from .tools_telemetry import compute_tool_telemetry, format_tool_telemetry_text
from .top import build_top_snapshot, render_top_dashboard, should_use_color
from .viewer import format_session_terminal
from .viewer import should_use_color as viewer_use_color
from .web import serve_ui
from .whatif import format_whatif_text, simulate_model_costs


def _fmt_tokens(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _ensure_indexed(store: SessionStore, *, no_sync: bool = False) -> None:
    if not no_sync:
        store.sync()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="session-loom",
        description=(
            "Search, visually replay, analyze, and hand off local AI coding sessions across "
            "all 14 local AI coding agents."
        ),
    )
    p.add_argument("--version", action="version", version=f"session-loom {__version__}")
    p.add_argument("--db", type=Path, default=None, help="Path to SQLite index database.")
    p.add_argument("--no-sync", action="store_true", help="Skip automatic incremental sync.")

    sub = p.add_subparsers(dest="command", required=True)

    # init (1-command safe onboarding wizard)
    sp_init = sub.add_parser(
        "init",
        help="1-command local setup: sync all 16 agents, enable 30-day purge shield, archive vault & configure MCP (dry-run by default; pass --apply).",
    )
    sp_init.add_argument(
        "--apply",
        action="store_true",
        help="Execute sync, retention fix, vault archive & MCP registration (default is safe dry-run).",
    )
    sp_init.add_argument("--no-guard", action="store_true", help="Skip Claude Code cleanupPeriodDays fix.")
    sp_init.add_argument("--no-archive", action="store_true", help="Skip permanent vault archiving.")
    sp_init.add_argument("--no-mcp", action="store_true", help="Skip MCP client auto-registration.")
    sp_init.add_argument("--days", type=int, default=3650, help="Retention days for Claude Code guard (default: 3650).")
    sp_init.add_argument("--json", action="store_true")

    # sync
    sp_sync = sub.add_parser("sync", help="Scan and incrementally index local coding agent sessions.")
    sp_sync.add_argument("--force", action="store_true", help="Re-parse all discovered files.")
    sp_sync.add_argument(
        "--agent",
        action="append",
        choices=SUPPORTED_AGENTS,
        help="Limit indexing to specific agent(s).",
    )
    sp_sync.add_argument("--json", action="store_true", help="Output JSON.")

    # list
    sp_list = sub.add_parser("list", help="List recent indexed coding sessions.")
    sp_list.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_list.add_argument("--project", default=None)
    sp_list.add_argument("--sort", choices=["recent", "cost", "tokens", "errors"], default="recent")
    sp_list.add_argument("--since", default=None, help="Filter sessions since date (YYYY-MM-DD) or window (e.g. 7d).")
    sp_list.add_argument("--has-errors", action="store_true", help="Only show sessions with tool errors.")
    sp_list.add_argument("--pinned", action="store_true", help="Only show pinned/bookmarked sessions.")
    sp_list.add_argument("--tag", default=None, help="Only show sessions carrying this tag.")
    sp_list.add_argument("--limit", type=int, default=20)
    sp_list.add_argument("--json", action="store_true")

    # search (aliases: grep, rg)
    sp_search = sub.add_parser(
        "search",
        aliases=["grep", "rg"],
        help="Full-text (FTS5 + CJK) or regex (-E) search across all 16 coding agents.",
    )
    sp_search.add_argument("query", help="Search query or regular expression (with -E/--regex).")
    sp_search.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_search.add_argument("--project", default=None)
    sp_search.add_argument("--since", default=None, help="Filter hits since date (YYYY-MM-DD) or window (e.g. 7d).")
    sp_search.add_argument(
        "--role",
        choices=("user", "assistant", "tool", "system"),
        default=None,
        help="Restrict matches to a specific turn role (e.g. user prompts or assistant replies).",
    )
    sp_search.add_argument(
        "-E",
        "--regex",
        action="store_true",
        help="Treat query as a case-insensitive regular expression.",
    )
    sp_search.add_argument("--no-color", action="store_true", help="Disable ANSI match highlighting.")
    sp_search.add_argument("--limit", type=int, default=15)
    sp_search.add_argument("--json", action="store_true")

    # show
    sp_show = sub.add_parser("show", help="Display a colorized session timeline in the terminal.")
    sp_show.add_argument(
        "session_id",
        nargs="?",
        default=None,
        help="Session ID/prefix (omit with --latest to inspect the most recent session).",
    )
    sp_show.add_argument("--latest", action="store_true", help="Show the most recently updated session.")
    sp_show.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None, help="Filter --latest by agent.")
    sp_show.add_argument("--project", default=None, help="Filter --latest by project.")
    sp_show.add_argument("--turns", default=None, help="1-based inclusive turn range (e.g. 5, 2-8, 5-, -10).")
    sp_show.add_argument("--role", choices=("user", "assistant", "tool", "system"), default=None, help="Filter turns by role.")
    sp_show.add_argument("--tools-only", action="store_true", help="Only show turns that invoked tools.")
    sp_show.add_argument("--errors-only", action="store_true", help="Only show turns/tool calls with errors.")
    sp_show.add_argument("-v", "--verbose", action="store_true", help="Show redacted tool output previews for all calls.")
    sp_show.add_argument("--max-turns", type=int, default=30)
    sp_show.add_argument("--color", action="store_true", help="Force ANSI colors.")
    sp_show.add_argument("--no-color", action="store_true", help="Disable ANSI colors.")
    sp_show.add_argument("--no-redact", action="store_true")
    sp_show.add_argument("--json", action="store_true")

    # handoff
    sp_ho = sub.add_parser("handoff", help="Generate a token-budgeted cross-agent handoff brief.")
    sp_ho.add_argument(
        "session_id",
        nargs="?",
        default=None,
        help="Session ID/prefix (omit with --latest to use most recent session).",
    )
    sp_ho.add_argument("--latest", action="store_true", help="Use most recently updated session.")
    sp_ho.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_ho.add_argument("--project", default=None)
    sp_ho.add_argument("--budget", type=int, default=1800, help="Target token budget.")
    sp_ho.add_argument("--format", choices=("markdown", "xml", "json"), default="markdown")
    sp_ho.add_argument("--no-redact", action="store_true")
    sp_ho.add_argument("-o", "--output", type=Path, default=None)

    # export
    sp_exp = sub.add_parser(
        "export",
        help="Export one session (.html/.md/.json) or bulk-export an Obsidian-ready folder with `--all -o <dir>`.",
    )
    sp_exp.add_argument("session_id", nargs="?", default=None, help="Session ID or prefix (omit when using --all).")
    sp_exp.add_argument("-o", "--output", type=Path, required=True, help="Output file path (.html/.md/.json) or directory (with --all).")
    sp_exp.add_argument("--all", dest="export_all", action="store_true", help="Bulk-export matching sessions into a directory with INDEX.md (and searchable index.html gallery for --format html).")
    sp_exp.add_argument("--format", choices=("markdown", "md", "json", "html"), default="markdown", help="Format for --all bulk export (default: markdown).")
    sp_exp.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None, help="Filter --all by agent.")
    sp_exp.add_argument("--project", default=None, help="Filter --all by project.")
    sp_exp.add_argument("--since", default=None, help="Filter --all by time window (e.g. 30d).")
    sp_exp.add_argument("--pinned", action="store_true", help="Only export pinned sessions with --all.")
    sp_exp.add_argument("--tag", default=None, help="Only export sessions with this tag with --all.")
    sp_exp.add_argument("--limit", type=int, default=500, help="Max sessions for --all (default: 500).")
    sp_exp.add_argument("--no-redact", action="store_true")
    sp_exp.add_argument("--json", action="store_true", help="Output JSON summary for --all.")

    # diff
    sp_diff = sub.add_parser(
        "diff",
        help="Compare two coding sessions side by side (tokens, cache hit, cost, efficiency & edited files).",
    )
    sp_diff.add_argument("left_id", help="Left session ID or prefix.")
    sp_diff.add_argument("right_id", help="Right session ID or prefix.")
    sp_diff.add_argument("--json", action="store_true")

    # watch
    sp_watch = sub.add_parser(
        "watch",
        help="Live-watch local coding agents, printing new/updated sessions and friction alerts in real time.",
    )
    sp_watch.add_argument("--interval", type=float, default=3.0, help="Poll interval in seconds.")
    sp_watch.add_argument("--auto-archive", action="store_true", help="Automatically archive updates to the local vault.")
    sp_watch.add_argument("--once", action="store_true", help="Run a single watch pass and exit (useful for cron/scripts).")

    # stats
    sp_stats = sub.add_parser("stats", help="Show cross-agent token, cache, and cost analytics.")
    sp_stats.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_stats.add_argument(
        "--since",
        default=None,
        help="Only include sessions updated within window (e.g. 24h, 7d, 30d, or 2026-12-01).",
    )
    sp_stats.add_argument(
        "--waste",
        action="store_true",
        help="Show top friction & token-burn sessions ranked by Friction Radar score and cost.",
    )
    sp_stats.add_argument(
        "--csv",
        action="store_true",
        help="Export per-session auto-redacted spend & token ledger as RFC 4180 CSV.",
    )
    sp_stats.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Write --csv (or --json) stats output to a file.",
    )
    sp_stats.add_argument("--json", action="store_true")

    # projects (cross-agent project portfolio table)
    sp_proj = sub.add_parser(
        "projects",
        help="Show cross-agent project portfolio with spend, cache savings, cache hit, errors & active agents.",
    )
    sp_proj.add_argument("--sort", choices=PROJECT_SORT_CHOICES, default="cost")
    sp_proj.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_proj.add_argument("--since", default=None, help="Filter sessions updated within window (e.g. 7d, 30d).")
    sp_proj.add_argument("--limit", type=int, default=30)
    sp_proj.add_argument("--json", action="store_true")

    # whatif (alias: simulate)
    sp_wi = sub.add_parser(
        "whatif",
        aliases=["simulate"],
        help="What-If Model Cost Simulator: re-price your real token/cache workload across frontier & fast models.",
    )
    sp_wi.add_argument(
        "--models",
        default=None,
        help="Comma-separated model names to compare (default: 9 frontier & fast models).",
    )
    sp_wi.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_wi.add_argument("--project", default=None)
    sp_wi.add_argument("--since", default=None, help="Filter sessions updated within window (e.g. 7d, 30d).")
    sp_wi.add_argument("--json", action="store_true")

    # report (self-contained executive HTML / Markdown telemetry report)
    sp_rep = sub.add_parser(
        "report",
        help="Generate a self-contained, Print-to-PDF ready HTML or Markdown executive telemetry report.",
    )
    sp_rep.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Write report to file (.html/.md/.json); prints to stdout when omitted.",
    )
    sp_rep.add_argument("--format", choices=("html", "markdown", "md", "json"), default=None)
    sp_rep.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_rep.add_argument("--project", default=None)
    sp_rep.add_argument("--since", default=None, help="Filter sessions updated within window (e.g. 7d, 30d).")
    sp_rep.add_argument("--json", action="store_true", help="Shortcut for --format json.")

    # log (alias: timeline) — git-log style chronological cross-agent work stream
    sp_log = sub.add_parser(
        "log",
        aliases=["timeline"],
        help="Git-log style chronological cross-agent work stream grouped by day (supports --stat and --oneline).",
    )
    sp_log.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_log.add_argument("--project", default=None)
    sp_log.add_argument("--since", default=None, help="Filter sessions updated within window (e.g. 24h, 7d, 30d).")
    sp_log.add_argument("--pinned", action="store_true", help="Only show pinned sessions.")
    sp_log.add_argument("--tag", default=None, help="Only show sessions carrying this tag.")
    sp_log.add_argument("--errors-only", action="store_true", help="Only show sessions with tool errors.")
    sp_log.add_argument("--stat", action="store_true", help="List edited files under each session (like git log --stat).")
    sp_log.add_argument("--oneline", action="store_true", help="Compact one-line-per-session format.")
    sp_log.add_argument("--limit", type=int, default=40)
    sp_log.add_argument("--color", action="store_true", help="Force ANSI colors.")
    sp_log.add_argument("--no-color", action="store_true", help="Disable ANSI colors.")
    sp_log.add_argument("--json", action="store_true")

    # top (terminal spend, token, cache & friction dashboard)
    sp_top = sub.add_parser(
        "top",
        help="Terminal spend, token, cache-hit & friction dashboard across all 16 coding agents (supports --watch).",
    )
    sp_top.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_top.add_argument(
        "--since",
        default=None,
        help="Only include sessions updated within window (e.g. 24h, 7d, 30d, or 2026-12-01).",
    )
    sp_top.add_argument("--limit", type=int, default=5, help="Rows to show in watchlist (default: 5).")
    sp_top.add_argument(
        "--budget",
        type=float,
        default=None,
        help="Optional spend guardrail in USD (displays progress gauge & warns at 80%%/100%%).",
    )
    sp_top.add_argument(
        "--fail-over-budget",
        action="store_true",
        help="Exit with code 2 when estimated spend exceeds --budget (useful in cron/CI alerts).",
    )
    sp_top.add_argument("--watch", action="store_true", help="Continuously refresh dashboard in place.")
    sp_top.add_argument("--interval", type=float, default=5.0, help="Refresh interval in seconds for --watch.")
    sp_top.add_argument("--no-color", action="store_true", help="Disable ANSI colors.")
    sp_top.add_argument("--json", action="store_true", help="Output structured JSON snapshot.")

    # diagnose
    sp_diag = sub.add_parser(
        "diagnose",
        help="Detect retry loops, file thrashing, error bursts, and cache waste in a session.",
    )
    sp_diag.add_argument("session_id", help="Session ID or prefix.")
    sp_diag.add_argument("--json", action="store_true")

    # blame
    sp_blame = sub.add_parser(
        "blame",
        help="Show every coding session across all agents that edited or read a file ('why did this change?').",
    )
    sp_blame.add_argument("file", help="File path or filename substring (e.g. 'redis_lock.py').")
    sp_blame.add_argument("--limit", type=int, default=20)
    sp_blame.add_argument("--json", action="store_true")

    # distill
    sp_dist = sub.add_parser(
        "distill",
        help="Deterministically distill a project's multi-agent sessions into AGENTS.md / CLAUDE.md.",
    )
    sp_dist.add_argument("--project", required=True, help="Project name or substring.")
    sp_dist.add_argument("--max-sessions", type=int, default=40)
    sp_dist.add_argument("--format", choices=("markdown", "json"), default="markdown")
    sp_dist.add_argument("-o", "--output", type=Path, default=None)

    # archive
    sp_arch = sub.add_parser(
        "archive",
        help="Snapshot all indexed sessions into a permanent local vault immune to 30-day tool purges.",
    )
    sp_arch.add_argument("--vault", type=Path, default=None, help="Custom vault directory.")
    sp_arch.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_arch.add_argument("--project", default=None)
    sp_arch.add_argument("--json", action="store_true")

    # guard
    sp_guard = sub.add_parser(
        "guard",
        help="Audit Claude Code's 30-day silent transcript deletion risk (and optionally fix settings.json).",
    )
    sp_guard.add_argument(
        "--fix",
        action="store_true",
        help="Set cleanupPeriodDays=3650 in ~/.claude/settings.json without touching other settings.",
    )
    sp_guard.add_argument("--days", type=int, default=3650, help="Retention days when using --fix.")
    sp_guard.add_argument("--json", action="store_true")

    # ui
    sp_ui = sub.add_parser("ui", help="Launch the local interactive Web UI.")
    sp_ui.add_argument("--host", default="127.0.0.1")
    sp_ui.add_argument("--port", type=int, default=4318)
    sp_ui.add_argument("--no-open", action="store_true", help="Do not open browser automatically.")

    # card
    sp_card = sub.add_parser(
        "card",
        help="Generate a shareable 1200x630 'AI Coding Footprint' SVG developer stats card (auto-redacted).",
    )
    sp_card.add_argument("-o", "--output", default="ai-coding-card.svg", help="Output SVG path (use '-' for stdout).")
    sp_card.add_argument("--days", type=int, default=None, help="Limit stats to the last N days (default: all time).")
    sp_card.add_argument("--theme", choices=["dark", "light"], default="dark")
    sp_card.add_argument("--title", default="AI Coding Footprint", help="Card heading title.")

    # doctor
    sp_doc = sub.add_parser(
        "doctor",
        help="Check all 16 local coding agent paths, index DB health, vault count & 30-day retention status.",
    )
    sp_doc.add_argument(
        "--vacuum",
        action="store_true",
        help="Optimize & VACUUM the local SQLite index database to reclaim unused disk space.",
    )
    sp_doc.add_argument("--json", action="store_true")

    # pr-notes (alias: why)
    sp_pr = sub.add_parser(
        "pr-notes",
        aliases=["why"],
        help="Generate a ready-to-paste GitHub PR 'AI Engineering Context & Why' summary from local git diff + sessions.",
    )
    sp_pr.add_argument("--base", help="Git base ref to diff against (auto-detects origin/main or main).")
    sp_pr.add_argument("--branch", help="Explicit git branch name to match.")
    sp_pr.add_argument("--project", help="Optional project name filter.")
    sp_pr.add_argument("-f", "--file", action="append", help="Explicit changed file(s) to match (repeatable).")
    sp_pr.add_argument("--collapsible", action="store_true", help="Wrap output in a GitHub <details> block.")
    sp_pr.add_argument("--max-sessions", type=int, default=12)
    sp_pr.add_argument("-o", "--output", help="Write Markdown output to a file instead of stdout.")
    sp_pr.add_argument("--json", action="store_true")

    # setup-mcp
    sp_smcp = sub.add_parser(
        "setup-mcp",
        help="Auto-configure `session-loom mcp` for Claude Code, Cursor, Codex, Gemini CLI & Antigravity (dry-run by default).",
    )
    sp_smcp.add_argument(
        "--client",
        action="append",
        choices=["claude", "cursor", "codex", "gemini", "antigravity", "all"],
        help="Target client(s) (repeatable; defaults to all detected clients).",
    )
    sp_smcp.add_argument(
        "--apply",
        action="store_true",
        help="Actually write config changes (creates .session-loom.bak backups first).",
    )
    sp_smcp.add_argument("--json", action="store_true")

    # resume (alias: teleport)
    sp_res = sub.add_parser(
        "resume",
        aliases=["teleport"],
        help="Print, copy, or launch a native resume or cross-agent teleport command for a session.",
    )
    sp_res.add_argument("session_id", nargs="?", help="Session ID or prefix (or pass --latest).")
    sp_res.add_argument("--latest", action="store_true", help="Use the most recently updated session.")
    sp_res.add_argument(
        "--into",
        choices=["claude", "codex", "gemini", "opencode", "aider", "clipboard"],
        help="Target agent to teleport into (omit for native resume when supported).",
    )
    sp_res.add_argument("--budget", type=int, default=1400, help="Handoff token budget for cross-agent teleport.")
    sp_res.add_argument("--copy", action="store_true", help="Copy command (or brief for --into clipboard) to clipboard.")
    sp_res.add_argument("--exec", dest="execute", action="store_true", help="Launch the resume/teleport command immediately.")
    sp_res.add_argument("--json", action="store_true")

    # digest (alias: standup)
    sp_dig = sub.add_parser(
        "digest",
        aliases=["standup"],
        help="Generate a deterministic daily standup or weekly engineering digest across all 12 coding agents.",
    )
    sp_dig.add_argument("--days", type=int, default=1, help="Number of days to summarize (default: 1 = last 24h).")
    sp_dig.add_argument("--project", help="Optional project name substring filter.")
    sp_dig.add_argument("--format", choices=["markdown", "slack", "json"], default="markdown")
    sp_dig.add_argument("-o", "--output", help="Write digest to a file instead of stdout.")

    # pin / unpin / tag
    sp_pin = sub.add_parser("pin", help="Pin/bookmark a session so it floats to the top and survives re-syncs.")
    sp_pin.add_argument("session_id", help="Session ID or unique prefix.")
    sp_pin.add_argument("--note", default=None, help="Optional personal note to attach while pinning.")
    sp_pin.add_argument("--json", action="store_true")

    sp_unpin = sub.add_parser("unpin", help="Remove pin/bookmark from a session.")
    sp_unpin.add_argument("session_id", help="Session ID or unique prefix.")
    sp_unpin.add_argument("--json", action="store_true")

    sp_tag = sub.add_parser(
        "tag",
        help="Add/remove tags or attach notes to a session (e.g. `session-loom tag a91f +redis -wip`), or list all tags with `--list`.",
    )
    sp_tag.add_argument("session_id", nargs="?", default=None, help="Session ID or unique prefix.")
    sp_tag.add_argument("tags", nargs="*", help="Tags to add (`+tag` or `tag`) or remove (`-tag`).")
    sp_tag.add_argument("--set", dest="set_tags", default=None, help="Replace all tags with comma-separated list.")
    sp_tag.add_argument("--note", default=None, help="Attach or update a persistent personal note.")
    sp_tag.add_argument("--clear-note", action="store_true", help="Clear any personal note on this session.")
    sp_tag.add_argument("--list", dest="list_all", action="store_true", help="List all tags and session counts.")
    sp_tag.add_argument("--json", action="store_true")

    # hook (git hook automation)
    sp_hook = sub.add_parser(
        "hook",
        help="Install, inspect, or remove non-destructive Git hooks (auto-archive on post-commit).",
    )
    sp_hook.add_argument(
        "hook_action",
        choices=["install", "status", "uninstall"],
        help="Action to perform on this Git repository's hooks.",
    )
    sp_hook.add_argument("--repo", type=Path, default=None, help="Git repository path (defaults to cwd).")
    sp_hook.add_argument(
        "--prepare-commit-msg",
        action="store_true",
        help="Also install a non-intrusive commented reminder in prepare-commit-msg.",
    )
    sp_hook.add_argument("--dry-run", action="store_true", help="Preview hook changes without writing.")
    sp_hook.add_argument("--json", action="store_true")

    # prompts (cross-agent prompt library)
    sp_pr = sub.add_parser(
        "prompts",
        help="Extract and rank your best reusable, auto-redacted prompts across all 16 coding agents.",
    )
    sp_pr.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_pr.add_argument("--project", default=None)
    sp_pr.add_argument("--since", default=None, help="Filter prompts since date (YYYY-MM-DD) or window (e.g. 30d).")
    sp_pr.add_argument(
        "--category",
        choices=["bugfix", "testing", "performance", "architecture", "security", "general"],
        default=None,
    )
    sp_pr.add_argument("--limit", type=int, default=20)
    sp_pr.add_argument("-o", "--output", type=Path, default=None, help="Write Markdown prompt library to a file.")
    sp_pr.add_argument("--json", action="store_true")

    # commands (cross-agent shell command explorer)
    sp_cmds = sub.add_parser(
        "commands",
        aliases=["cmd", "history"],
        help="Search, deduplicate & audit auto-redacted shell commands executed across all 16 coding agents.",
    )
    sp_cmds.add_argument("query", nargs="?", default=None, help="Optional substring filter on command, project, or agent.")
    sp_cmds.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_cmds.add_argument("--project", default=None)
    sp_cmds.add_argument("--since", default=None, help="Filter sessions updated since date or window (e.g. 30d).")
    sp_cmds.add_argument("--failed", action="store_true", help="Show only commands with at least one failed run.")
    sp_cmds.add_argument("--succeeded", action="store_true", help="Show only commands with at least one successful run.")
    sp_cmds.add_argument("--limit", type=int, default=30)
    sp_cmds.add_argument("-o", "--output", type=Path, default=None, help="Write Markdown command history to a file.")
    sp_cmds.add_argument("--json", action="store_true")

    # tools (cross-agent tool & MCP server reliability telemetry)
    sp_tools = sub.add_parser(
        "tools",
        help="Show cross-agent tool call volume, category mix, MCP server rollups & failure rates across all 16 agents.",
    )
    sp_tools.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_tools.add_argument("--project", default=None)
    sp_tools.add_argument("--since", default=None, help="Filter sessions updated since date or window (e.g. 30d).")
    sp_tools.add_argument("--failed", action="store_true", help="Rank only tools with errors (flakiest first).")
    sp_tools.add_argument("--limit", type=int, default=25)
    sp_tools.add_argument("--json", action="store_true")

    # audit (local transcript secret-leak scanner)
    sp_aud = sub.add_parser(
        "audit",
        help="Scan local transcripts across all 16 agents for plaintext API keys, tokens, and secrets (masked output only).",
    )
    sp_aud.add_argument("--agent", choices=SUPPORTED_AGENTS, default=None)
    sp_aud.add_argument("--project", default=None)
    sp_aud.add_argument("--since", default=None, help="Filter sessions updated since date or window (e.g. 30d).")
    sp_aud.add_argument("--limit", type=int, default=50)
    sp_aud.add_argument(
        "--fail-on-secrets",
        action="store_true",
        help="Exit with code 2 when any plaintext credential finding is detected.",
    )
    sp_aud.add_argument("--json", action="store_true")

    # completion
    sp_comp = sub.add_parser(
        "completion",
        help="Print shell tab-completion script for bash, zsh, or fish.",
    )
    sp_comp.add_argument("shell", choices=["bash", "zsh", "fish"])

    # mcp
    sub.add_parser("mcp", help="Run zero-config stdio MCP server for cross-agent session memory.")

    # Allow global --db / --no-sync flags after any subcommand too (e.g. `session-loom stats --no-sync`).
    seen_subparsers: set[int] = set()
    for sp in sub.choices.values():
        if id(sp) in seen_subparsers:
            continue
        seen_subparsers.add(id(sp))
        sp.add_argument(
            "--db",
            type=Path,
            default=argparse.SUPPRESS,
            help="Path to SQLite index database.",
        )
        sp.add_argument(
            "--no-sync",
            action="store_true",
            default=argparse.SUPPRESS,
            help="Skip automatic incremental sync.",
        )

    return p


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    with SessionStore(args.db) as store:
        if args.command == "init":
            rep = run_init(
                store,
                apply=args.apply,
                sync=not args.no_sync,
                fix_guard=not args.no_guard,
                archive=not args.no_archive,
                setup_mcp=not args.no_mcp,
                retention_days=args.days,
            )
            if args.json:
                print(json.dumps(rep, indent=2, ensure_ascii=False))
            else:
                print(format_init_text(rep))
            return 0

        if args.command == "sync":
            report = store.sync(
                agents=set(args.agent) if args.agent else None,
                force=args.force,
            )
            if args.json:
                print(
                    json.dumps(
                        {
                            "scanned_sources": report.scanned_sources,
                            "indexed_sessions": report.indexed_sessions,
                            "skipped_unchanged": report.skipped_unchanged,
                            "total_sessions": report.total_sessions,
                        },
                        indent=2,
                    )
                )
            else:
                print(
                    f"Synced {report.indexed_sessions} session(s) "
                    f"({report.skipped_unchanged} unchanged sources skipped; "
                    f"{report.total_sessions} total indexed in {store.db_path})."
                )
            return 0

        if args.command == "list":
            _ensure_indexed(store, no_sync=args.no_sync)
            items = store.list_sessions(
                agent=args.agent,
                project=args.project,
                sort_by=args.sort,
                since=args.since,
                has_errors=args.has_errors,
                pinned_only=args.pinned,
                tag=args.tag,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps(items, indent=2, ensure_ascii=False))
                return 0
            if not items:
                print("No sessions indexed. Run `session-loom sync` or check local agent paths.")
                return 0
            for s in items:
                tok = _fmt_tokens(s["usage"]["total_tokens"])
                dt_str = (s["updated_at"] or "")[:16].replace("T", " ")
                star = "★ " if s.get("pinned") else "  "
                tag_suffix = (
                    "  [" + " ".join(f"#{t}" for t in s.get("tags", [])[:4]) + "]"
                    if s.get("tags")
                    else ""
                )
                print(
                    f"{star}[{s['agent']:11s}] {dt_str:16s} | {s['project'][:18]:18s} | "
                    f"{s['turn_count']:3d}t {tok:>6s} | {s['id'][:22]:22s} | {s['title'][:52]}{tag_suffix}"
                )
            return 0

        if args.command in ("search", "grep", "rg"):
            _ensure_indexed(store, no_sync=args.no_sync)
            try:
                hits = store.search(
                    args.query,
                    agent=args.agent,
                    project=args.project,
                    since=args.since,
                    role=args.role,
                    regex=args.regex,
                    limit=args.limit,
                )
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                return 1
            if args.json:
                print(
                    json.dumps(
                        [{**h.to_dict(), "snippet": redact_str(h.snippet)} for h in hits],
                        indent=2,
                        ensure_ascii=False,
                    )
                )
                return 0
            if not hits:
                print(f"No matches for: {args.query}")
                return 0
            use_color = should_use_color(args.no_color)
            for h in hits:
                snip = redact_str(h.snippet)
                if use_color:
                    snip = snip.replace("[[", "\033[1;33m").replace("]]", "\033[0m")
                print(
                    f"[{h.agent}] {h.session_id} (turn #{h.turn_index + 1}, {h.role}) — {redact_str(h.title)}"
                )
                print(f"  {snip}")
            return 0

        if args.command == "show":
            _ensure_indexed(store, no_sync=args.no_sync)
            sid = args.session_id
            if not sid:
                if not args.latest:
                    print("Provide a session_id or pass --latest.", file=sys.stderr)
                    return 2
                recent = store.list_sessions(agent=args.agent, project=args.project, limit=1)
                if not recent:
                    print("No matching sessions found.", file=sys.stderr)
                    return 1
                sid = recent[0]["id"]
            sess = store.get_session(sid)
            if sess is None:
                print(f"Session not found: {sid}", file=sys.stderr)
                return 1
            if args.json:
                payload, _ = redact_session_payload(sess, redact=not args.no_redact)
                print(json.dumps(payload, indent=2, ensure_ascii=False))
                return 0
            try:
                out = format_session_terminal(
                    sess,
                    turns_spec=args.turns,
                    max_turns=args.max_turns,
                    role=args.role,
                    tools_only=args.tools_only,
                    errors_only=args.errors_only,
                    verbose=args.verbose,
                    redact=not args.no_redact,
                    color=viewer_use_color(force_color=args.color, no_color=args.no_color),
                )
            except ValueError as exc:
                print(f"Invalid --turns range: {exc}", file=sys.stderr)
                return 2
            print(out)
            return 0

        if args.command == "handoff":
            _ensure_indexed(store, no_sync=args.no_sync)
            sid = args.session_id
            if not sid:
                if not args.latest:
                    print("Provide a session_id or pass --latest.", file=sys.stderr)
                    return 2
                recent = store.list_sessions(
                    agent=args.agent, project=args.project, limit=1
                )
                if not recent:
                    print("No matching sessions found.", file=sys.stderr)
                    return 1
                sid = recent[0]["id"]
            sess = store.get_session(sid)
            if sess is None:
                print(f"Session not found: {sid}", file=sys.stderr)
                return 1
            brief = generate_handoff(
                sess,
                token_budget=args.budget,
                fmt=args.format,
                redact=not args.no_redact,
            )
            if args.output:
                args.output.write_text(brief, encoding="utf-8")
                print(f"Wrote handoff brief to {args.output}")
            else:
                print(brief)
            return 0

        if args.command == "export":
            _ensure_indexed(store, no_sync=args.no_sync)
            if args.export_all:
                fmt = "markdown" if args.format in ("md", "markdown") else args.format
                rep = export_collection(
                    store,
                    args.output,
                    fmt=fmt,
                    agent=args.agent,
                    project=args.project,
                    since=args.since,
                    pinned_only=args.pinned,
                    tag=args.tag,
                    limit=args.limit,
                    redact=not args.no_redact,
                )
                if args.json:
                    print(json.dumps(rep, indent=2, ensure_ascii=False))
                else:
                    extra = f", gallery: {rep['gallery_path']}" if rep.get("gallery_path") else ""
                    print(
                        f"Exported {rep['exported_sessions']} session(s) across {rep['projects']} project(s) "
                        f"to {rep['output_dir']} (index: {rep['index_path']}{extra})"
                    )
                return 0
            if not args.session_id:
                print("Pass a session_id or `--all` to bulk-export.", file=sys.stderr)
                return 1
            sess = store.get_session(args.session_id)
            if sess is None:
                print(f"Session not found: {args.session_id}", file=sys.stderr)
                return 1
            args.output.parent.mkdir(parents=True, exist_ok=True)
            if args.output.suffix.lower() in (".md", ".markdown"):
                ann = store.get_annotation(sess.id)
                out_text = export_markdown(sess, redact=not args.no_redact, annotation=ann)
                args.output.write_text(out_text, encoding="utf-8")
                print(f"Exported redacted Markdown transcript to {args.output}")
            elif args.output.suffix.lower() == ".json":
                out_text = export_json(sess, redact=not args.no_redact)
                args.output.write_text(out_text, encoding="utf-8")
                print(f"Exported redacted JSON transcript to {args.output}")
            else:
                out_text = export_standalone_html(sess, redact=not args.no_redact)
                args.output.write_text(out_text, encoding="utf-8")
                print(f"Exported standalone HTML replay to {args.output}")
            return 0

        if args.command == "diff":
            _ensure_indexed(store, no_sync=args.no_sync)
            left = store.get_session(args.left_id)
            right = store.get_session(args.right_id)
            if left is None:
                print(f"Left session not found: {args.left_id}", file=sys.stderr)
                return 1
            if right is None:
                print(f"Right session not found: {args.right_id}", file=sys.stderr)
                return 1
            comp = compare_sessions(left, right)
            if args.json:
                print(json.dumps(comp, indent=2, ensure_ascii=False))
            else:
                print(format_comparison_markdown(comp))
            return 0

        if args.command == "watch":
            import time

            print(
                f"Watching local coding agents every {args.interval:.1f}s "
                f"(auto-archive={'on' if args.auto_archive else 'off'})… Press Ctrl+C to stop."
            )
            seen_turns: dict[str, int] = {
                s["id"]: int(s["turn_count"]) for s in store.list_sessions(limit=500)
            }
            try:
                while True:
                    rep = store.sync()
                    if rep.indexed_sessions > 0:
                        for s in store.list_sessions(limit=50):
                            prev = seen_turns.get(s["id"], -1)
                            cur_t = int(s["turn_count"])
                            if cur_t != prev:
                                seen_turns[s["id"]] = cur_t
                                full = store.get_session(s["id"])
                                diag = diagnose_session(full) if full else {"grade": "?", "findings": []}
                                flag = (
                                    f" ⚠️ {diag['findings'][0]['title']}"
                                    if diag["findings"]
                                    else f" Grade {diag['grade']}"
                                )
                                print(
                                    f"[{s['agent']:11s}] {s['project'][:16]:16s} | "
                                    f"{cur_t:3d}t {_fmt_tokens(s['usage']['total_tokens']):>6s} |{flag} | {s['title'][:48]}"
                                )
                        if args.auto_archive:
                            archive_sessions(store)
                    if args.once:
                        break
                    time.sleep(max(0.5, args.interval))
            except KeyboardInterrupt:
                print("\nStopped watching.")
            return 0

        if args.command == "stats":
            _ensure_indexed(store, no_sync=args.no_sync)
            if args.csv:
                csv_text = export_sessions_csv(store, agent=args.agent, since=args.since)
                if args.output:
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                    args.output.write_text(csv_text, encoding="utf-8")
                    row_count = max(0, len(csv_text.splitlines()) - 1)
                    print(f"Wrote {row_count} session row(s) to {args.output}")
                else:
                    print(csv_text, end="")
                return 0
            data = compute_analytics(store, agent=args.agent, since=args.since)
            if args.waste:
                waste = compute_waste_leaderboard(store, agent=args.agent, since=args.since, limit=8)
                data["waste_leaderboard"] = waste
            if args.json:
                rendered_json = json.dumps(data, indent=2, ensure_ascii=False)
                if args.output:
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                    args.output.write_text(rendered_json + "\n", encoding="utf-8")
                    print(f"Wrote JSON stats to {args.output}")
                else:
                    print(rendered_json)
                return 0
            u = data["usage"]
            print(f"Sessions: {data['total_sessions']}  Turns: {data['total_turns']}  Tools: {data['total_tool_calls']}")
            saved = float(data.get("cache_savings_usd") or 0.0)
            print(
                f"Tokens: {_fmt_tokens(u['total_tokens'])} "
                f"(in {_fmt_tokens(u['input_tokens'])}, out {_fmt_tokens(u['output_tokens'])}, "
                f"cache-read {_fmt_tokens(u['cache_read_tokens'])}, hit {u['cache_hit_ratio']*100:.1f}%)  "
                f"Est. API Cost: ${data['estimated_cost_usd']:.2f}  "
                f"Cache Saved: ${saved:.2f}"
            )
            if data["by_agent"]:
                print("\nBy Agent:")
                for a in data["by_agent"]:
                    print(
                        f"  {a['agent']:12s}  {a['sessions']:4d} sessions  "
                        f"{_fmt_tokens(a['total_tokens']):>8s} tok  ${a['estimated_cost_usd']:.2f}"
                    )
            if data.get("by_model"):
                print("\nBy Model:")
                for m in data["by_model"][:8]:
                    m_saved = float(m.get("cache_savings_usd") or 0.0)
                    saved_note = f"  (saved ${m_saved:.2f})" if m_saved >= 0.01 else ""
                    print(
                        f"  {m['model'][:26]:26s}  {m['sessions']:4d} sessions  "
                        f"{_fmt_tokens(m['total_tokens']):>8s} tok  ${m['estimated_cost_usd']:.2f}{saved_note}"
                    )
            if data["by_project"]:
                print("\nTop Projects:")
                for pr in data["by_project"][:8]:
                    print(
                        f"  {pr['project'][:24]:24s}  {pr['sessions']:3d} sessions  "
                        f"({','.join(pr['agents'])})  ${pr['estimated_cost_usd']:.2f}"
                    )
            if args.waste and data.get("waste_leaderboard"):
                print("\nFriction & Token-Burn Hotspots:")
                for item in data["waste_leaderboard"]:
                    print(
                        f"  [{item['grade']} {item['score']:3d}] {item['agent']:11s} "
                        f"${item['estimated_cost_usd']:6.2f}  {item['top_finding']:30s}  "
                        f"{item['title'][:42]}"
                    )
            return 0

        if args.command == "diagnose":
            _ensure_indexed(store, no_sync=args.no_sync)
            sess = store.get_session(args.session_id)
            if sess is None:
                print(f"Session not found: {args.session_id}", file=sys.stderr)
                return 1
            diag = diagnose_session(sess)
            if args.json:
                print(json.dumps(diag, indent=2, ensure_ascii=False))
                return 0
            print(
                f"Session {diag['session_id']}  |  Efficiency Grade: {diag['grade']} ({diag['score']}/100)  "
                f"|  Cache Hit: {diag['cache_hit_ratio'] * 100:.1f}%  |  Errors: {diag['error_count']}"
            )
            if not diag["findings"]:
                print("No friction or token-waste anomalies detected.")
            for f in diag["findings"]:
                print(f"  [{f['severity'].upper():7s}] {f['code']}: {f['title']} — {f['detail']}")
            return 0

        if args.command == "blame":
            _ensure_indexed(store, no_sync=args.no_sync)
            res = blame_file(store, args.file, limit=args.limit)
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
                return 0
            if not res["matches"]:
                print(f"No sessions found touching: {args.file}")
                return 0
            print(f"Sessions touching `{args.file}` ({res['total_matches']} found):")
            for m in res["matches"]:
                dt = (m["updated_at"] or "")[:16].replace("T", " ")
                print(
                    f"\n[{m['agent']:11s}] {dt} | {m['action'].upper():6s} | {m['session_id']} — {m['title']}"
                )
                print(f"  Paths: {', '.join(m['matched_paths'])}")
                if m["why_prompt"]:
                    print(f"  Why:   {m['why_prompt'].splitlines()[0][:140]}")
                if m["outcome"]:
                    print(f"  Result:{m['outcome'].splitlines()[0][:140]}")
            return 0

        if args.command == "distill":
            _ensure_indexed(store, no_sync=args.no_sync)
            out = distill_project_memory(
                store,
                args.project,
                max_sessions=args.max_sessions,
                fmt=args.format,
            )
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(out, encoding="utf-8")
                print(f"Wrote distilled project memory to {args.output}")
            else:
                print(out)
            return 0

        if args.command == "archive":
            _ensure_indexed(store, no_sync=args.no_sync)
            rep = archive_sessions(
                store,
                vault_dir=args.vault,
                agent=args.agent,
                project=args.project,
            )
            if args.json:
                print(json.dumps(rep, indent=2, ensure_ascii=False))
            else:
                print(
                    f"Vault updated at {rep['vault_dir']}: "
                    f"+{rep['archived_new']} new, {rep['updated']} updated, "
                    f"{rep['unchanged']} unchanged ({rep['total_processed']} total)."
                )
            return 0

        if args.command == "guard":
            _ensure_indexed(store, no_sync=args.no_sync)
            if args.fix:
                target = apply_claude_retention_fix(days=args.days)
                if not args.json:
                    print(f"Updated {target} -> cleanupPeriodDays = {args.days}")
            audit = audit_claude_retention(store)
            if args.json:
                print(json.dumps(audit.to_dict(), indent=2, ensure_ascii=False))
                return 0
            status = "AT RISK (30-day default purge!)" if audit.at_risk_default_30d else "PROTECTED"
            print(f"Claude Code Retention Status: {status}")
            print(
                f"  Settings: {audit.claude_settings_path} "
                f"(cleanupPeriodDays={audit.cleanup_period_days or 'unset -> 30d default'})"
            )
            print(
                f"  Claude sessions: {audit.claude_sessions_total} "
                f"| Expiring within 7d: {audit.sessions_expiring_within_7d} "
                f"| Oldest: {audit.oldest_claude_age_days}d "
                f"| Vault backups: {audit.vault_archived_count}"
            )
            print(f"  Next step: {audit.recommendation}")
            return 0

        if args.command == "ui":
            _ensure_indexed(store, no_sync=args.no_sync)
            serve_ui(store, host=args.host, port=args.port, open_browser=not args.no_open)
            return 0

        if args.command == "card":
            _ensure_indexed(store, no_sync=args.no_sync)
            svg = generate_card_svg(store, days=args.days, theme=args.theme, title=args.title)
            if args.output == "-":
                print(svg)
            else:
                out = Path(args.output)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(svg, encoding="utf-8")
                print(f"Wrote shareable SVG card to {out} ({len(svg):,} bytes)")
            return 0

        if args.command == "doctor":
            _ensure_indexed(store, no_sync=args.no_sync)
            rep = run_doctor(store, vacuum=args.vacuum)
            if args.json:
                print(json.dumps(rep, indent=2, ensure_ascii=False))
            else:
                print(format_doctor_text(rep))
            return 0

        if args.command in ("pr-notes", "why"):
            _ensure_indexed(store, no_sync=args.no_sync)
            files = list(args.file) if args.file else []
            branch = args.branch or ""
            project = args.project or ""
            if not files and not branch:
                ctx = detect_git_context(base=args.base)
                files = ctx["files"]
                branch = ctx["branch"]
                if not project and ctx["in_git_repo"] and not files:
                    project = ctx["repo"]
            res = generate_pr_notes(
                store,
                files=files,
                branch=branch,
                project=project,
                max_sessions=args.max_sessions,
                collapsible=args.collapsible,
            )
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            elif args.output:
                out = Path(args.output)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(res["markdown"], encoding="utf-8")
                print(f"Wrote PR notes ({res['matched_sessions']} sessions) to {out}")
            else:
                print(res["markdown"])
            return 0

        if args.command == "setup-mcp":
            rep = setup_mcp_clients(clients=args.client, apply=args.apply)
            if args.json:
                print(json.dumps(rep, indent=2, ensure_ascii=False))
            else:
                print(format_setup_mcp_text(rep))
            return 0

        if args.command in ("resume", "teleport"):
            import os
            import subprocess

            _ensure_indexed(store, no_sync=args.no_sync)
            if args.latest or not args.session_id:
                recent = store.list_sessions(limit=1)
                if not recent:
                    print("No indexed sessions found.", file=sys.stderr)
                    return 1
                sid = recent[0]["id"]
            else:
                sid = args.session_id
            session = store.get_session(sid)
            if session is None:
                print(f"Session not found: {sid}", file=sys.stderr)
                return 1
            plan = build_resume_plan(session, into=args.into, token_budget=args.budget)
            if args.copy or args.into == "clipboard":
                payload = plan["handoff"] if (args.into == "clipboard" and plan["handoff"]) else plan["command"]
                ok, tool = copy_to_clipboard(payload)
                if not args.json:
                    note = f"Copied to clipboard via {tool}." if ok else "Clipboard utility not found; printing below."
                    print(note, file=sys.stderr)
            if args.execute and plan["argv"]:
                cwd = os.path.expanduser(plan["cwd"]) if plan["cwd"] else None
                return subprocess.call(plan["argv"], cwd=cwd)
            if args.json:
                print(json.dumps(plan, indent=2, ensure_ascii=False))
            else:
                print(f"# Mode: {plan['mode']} ({plan['source_agent']} -> {plan['target_agent']})")
                print(plan["command"])
            return 0

        if args.command in ("digest", "standup"):
            _ensure_indexed(store, no_sync=args.no_sync)
            dig = build_digest(store, days=args.days, project=args.project)
            out_text = format_digest(dig, fmt=args.format)
            if args.output:
                out = Path(args.output)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(out_text, encoding="utf-8")
                print(f"Wrote digest ({dig['total_sessions']} sessions) to {out}")
            else:
                print(out_text)
            return 0

        if args.command in ("log", "timeline"):
            _ensure_indexed(store, no_sync=args.no_sync)
            tl = build_timeline(
                store,
                agent=args.agent,
                project=args.project,
                since=args.since,
                pinned_only=args.pinned,
                tag=args.tag,
                errors_only=args.errors_only,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps(tl, indent=2, ensure_ascii=False))
            else:
                print(
                    format_timeline_text(
                        tl,
                        stat=args.stat,
                        oneline=args.oneline,
                        color=viewer_use_color(force_color=args.color, no_color=args.no_color),
                    )
                )
            return 0

        if args.command in ("pin", "unpin"):
            _ensure_indexed(store, no_sync=args.no_sync)
            try:
                res = store.set_annotation(
                    args.session_id,
                    pinned=(args.command == "pin"),
                    note=getattr(args, "note", None),
                )
            except KeyError:
                print(f"Session not found: {args.session_id}", file=sys.stderr)
                return 1
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                verb = "Pinned ★" if res["pinned"] else "Unpinned"
                print(f"{verb} {res['session_id']}")
            return 0

        if args.command == "tag":
            _ensure_indexed(store, no_sync=args.no_sync)
            if args.list_all or not args.session_id:
                tag_rows = store.list_tags()
                if args.json:
                    print(json.dumps(tag_rows, indent=2, ensure_ascii=False))
                elif not tag_rows:
                    print("No tags yet. Add one with `session-loom tag <session_id> +architecture`.")
                else:
                    for tr in tag_rows:
                        print(f"#{tr['tag']:24s} {tr['count']} session(s)")
                return 0
            add_tags: list[str] = []
            remove_tags: list[str] = []
            for raw_t in args.tags:
                if raw_t.startswith("-"):
                    remove_tags.append(raw_t[1:])
                elif raw_t.startswith("+"):
                    add_tags.append(raw_t[1:])
                else:
                    add_tags.append(raw_t)
            set_tags = (
                [t.strip() for t in args.set_tags.split(",") if t.strip()]
                if args.set_tags is not None
                else None
            )
            note_val = "" if args.clear_note else args.note
            try:
                res = store.set_annotation(
                    args.session_id,
                    tags=set_tags,
                    add_tags=add_tags or None,
                    remove_tags=remove_tags or None,
                    note=note_val,
                )
            except KeyError:
                print(f"Session not found: {args.session_id}", file=sys.stderr)
                return 1
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                tags_disp = " ".join(f"#{t}" for t in res["tags"]) or "(none)"
                print(f"{res['session_id']}  tags: {tags_disp}" + (f"  note: {res['note']}" if res["note"] else ""))
            return 0

        if args.command == "projects":
            _ensure_indexed(store, no_sync=args.no_sync)
            items = list_project_portfolio(
                store,
                sort_by=args.sort,
                agent=args.agent,
                since=args.since,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps(items, indent=2, ensure_ascii=False))
            else:
                print(format_projects_text(items))
            return 0

        if args.command in ("whatif", "simulate"):
            _ensure_indexed(store, no_sync=args.no_sync)
            model_list = [m.strip() for m in args.models.split(",") if m.strip()] if args.models else None
            rep = simulate_model_costs(
                store,
                models=model_list,
                agent=args.agent,
                project=args.project,
                since=args.since,
            )
            if args.json:
                print(json.dumps(rep, indent=2, ensure_ascii=False))
            else:
                print(format_whatif_text(rep))
            return 0

        if args.command == "report":
            _ensure_indexed(store, no_sync=args.no_sync)
            data = build_report_data(
                store,
                agent=args.agent,
                project=args.project,
                since=args.since,
            )
            fmt = "json" if args.json else args.format
            if fmt is None:
                if args.output and args.output.suffix.lower() in (".md", ".markdown"):
                    fmt = "markdown"
                elif args.output and args.output.suffix.lower() == ".json":
                    fmt = "json"
                elif args.output:
                    fmt = "html"
                else:
                    fmt = "markdown"
            if fmt in ("md", "markdown"):
                out_text = render_report_markdown(data)
            elif fmt == "json":
                out_text = json.dumps(data, indent=2, ensure_ascii=False)
            else:
                out_text = render_report_html(data)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(out_text, encoding="utf-8")
                print(f"Wrote {fmt} executive telemetry report to {args.output}")
            else:
                print(out_text)
            return 0

        if args.command in ("log", "timeline"):
            _ensure_indexed(store, no_sync=args.no_sync)
            tl = build_timeline(
                store,
                agent=args.agent,
                project=args.project,
                since=args.since,
                pinned_only=args.pinned,
                tag=args.tag,
                errors_only=args.errors_only,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps(tl, indent=2, ensure_ascii=False))
            else:
                print(
                    format_timeline_text(
                        tl,
                        stat=args.stat,
                        oneline=args.oneline,
                        color=viewer_use_color(force_color=args.color, no_color=args.no_color),
                    )
                )
            return 0

        if args.command == "top":
            import shutil
            import time

            use_color = should_use_color(no_color=args.no_color)
            cols = shutil.get_terminal_size(fallback=(96, 30)).columns
            if args.watch and not args.json:
                try:
                    while True:
                        _ensure_indexed(store, no_sync=args.no_sync)
                        snap = build_top_snapshot(
                            store,
                            agent=args.agent,
                            since=args.since,
                            budget_usd=args.budget,
                            limit=args.limit,
                        )
                        sys.stdout.write("\033[2J\033[H")
                        print(render_top_dashboard(snap, color=use_color, width=cols))
                        print(f"  Refreshing every {args.interval:g}s — press Ctrl+C to exit.")
                        sys.stdout.flush()
                        time.sleep(max(0.5, args.interval))
                except KeyboardInterrupt:
                    return 0
            _ensure_indexed(store, no_sync=args.no_sync)
            snap = build_top_snapshot(
                store,
                agent=args.agent,
                since=args.since,
                budget_usd=args.budget,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps(snap, indent=2, ensure_ascii=False))
            else:
                print(render_top_dashboard(snap, color=use_color, width=cols))
            if (
                args.fail_over_budget
                and isinstance(snap.get("budget"), dict)
                and snap["budget"]["status"] == "over"
            ):
                return 2
            return 0

        if args.command == "hook":
            if args.hook_action == "status":
                rep = git_hooks_status(args.repo)
            elif args.hook_action == "install":
                rep = install_git_hooks(
                    args.repo,
                    post_commit=True,
                    prepare_commit_msg=args.prepare_commit_msg,
                    dry_run=args.dry_run,
                )
            else:
                rep = uninstall_git_hooks(args.repo)
            if not rep.get("in_git_repo"):
                if args.json:
                    print(json.dumps(rep, indent=2))
                else:
                    print("Not inside a Git repository. Pass --repo <path> or cd into a Git repo.", file=sys.stderr)
                return 1
            if args.json:
                print(json.dumps(rep, indent=2, ensure_ascii=False))
            else:
                print(f"Git hooks directory: {rep['hooks_dir']}")
                rows = rep.get("hooks") if args.hook_action == "status" else rep.get("results")
                for item in rows or []:
                    st = (
                        "installed"
                        if item.get("installed")
                        else ("not_installed" if args.hook_action == "status" else item.get("status"))
                    )
                    print(f"  - {item['hook']:<20s} {st}  ({item['path']})")
            return 0

        if args.command == "prompts":
            _ensure_indexed(store, no_sync=args.no_sync)
            items = extract_prompts(
                store,
                agent=args.agent,
                project=args.project,
                since=args.since,
                category=args.category,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps(items, indent=2, ensure_ascii=False))
                return 0
            md = format_prompts_markdown(items)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(md, encoding="utf-8")
                print(f"Wrote {len(items)} prompt(s) to {args.output}")
            else:
                print(md)
            return 0

        if args.command in ("commands", "cmd", "history"):
            _ensure_indexed(store, no_sync=args.no_sync)
            status_filter = "failed" if args.failed else ("succeeded" if args.succeeded else None)
            rep = extract_commands(
                store,
                query=args.query,
                agent=args.agent,
                project=args.project,
                since=args.since,
                status=status_filter,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps(rep, indent=2, ensure_ascii=False))
                return 0
            if args.output:
                md = format_commands_markdown(rep)
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(md, encoding="utf-8")
                print(f"Wrote {len(rep['commands'])} command(s) to {args.output}")
                return 0
            print(
                f"Shell Commands: {rep['unique_commands']} unique  "
                f"({rep['total_executions']} runs · {rep['failed_executions']} failed)"
            )
            if not rep["commands"]:
                print("No matching shell commands found.")
                return 0
            for item in rep["commands"]:
                rate = int(round(float(item["success_rate"]) * 100))
                ags = ",".join(item["agents"][:3])
                projs = ",".join(item["projects"][:2])
                print(
                    f"  ×{item['runs']:<3d} [{rate:>3d}% ok · {item['error_runs']} err] "
                    f"({ags} · {projs})  {item['command']}"
                )
            return 0

        if args.command == "tools":
            _ensure_indexed(store, no_sync=args.no_sync)
            rep = compute_tool_telemetry(
                store,
                agent=args.agent,
                project=args.project,
                since=args.since,
                failed_only=args.failed,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps(rep, indent=2, ensure_ascii=False))
            else:
                print(format_tool_telemetry_text(rep))
            return 0

        if args.command == "audit":
            _ensure_indexed(store, no_sync=args.no_sync)
            rep = audit_secrets(
                store,
                agent=args.agent,
                project=args.project,
                since=args.since,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps(rep, indent=2, ensure_ascii=False))
            else:
                print(format_audit_text(rep))
            if args.fail_on_secrets and rep["total_findings"] > 0:
                return 2
            return 0

        if args.command == "completion":
            print(generate_completion(args.shell), end="")
            return 0

        if args.command == "mcp":
            server = McpServer(store, auto_sync=not args.no_sync)
            server.serve_stdio()
            return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
