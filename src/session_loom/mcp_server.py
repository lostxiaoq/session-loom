"""Zero-dependency stdio MCP server exposing cross-agent session memory to any coding agent."""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from . import __version__
from .analytics import compute_analytics, compute_waste_leaderboard
from .audit import audit_secrets
from .commands import extract_commands
from .compare import compare_sessions
from .diagnostics import diagnose_session
from .digest import build_digest, format_digest
from .distill import blame_file, distill_project_memory
from .handoff import generate_handoff
from .pr_notes import generate_pr_notes
from .projects import list_project_portfolio
from .prompts import extract_prompts
from .redactor import redact_str
from .report import build_report_data, render_report_markdown
from .store import SessionStore
from .tools_telemetry import compute_tool_telemetry
from .whatif import simulate_model_costs

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_sessions",
        "description": (
            "Full-text search across past local coding sessions from Claude Code, Codex, "
            "Gemini CLI, Antigravity, Pi, Hermes, and OpenCode. Use when recalling previous "
            "debugging decisions, fixes, commands, or architectural discussions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keywords (English or CJK) or regex pattern when regex=true."},
                "agent": {
                    "type": "string",
                    "description": "Optional agent filter across all 16 supported coding agents.",
                },
                "project": {"type": "string", "description": "Optional project name substring filter."},
                "since": {"type": "string", "description": "Optional date (YYYY-MM-DD) or window like '7d'."},
                "role": {
                    "type": "string",
                    "enum": ["user", "assistant", "tool", "system"],
                    "description": "Optional turn role filter (e.g. 'user' for prompts only, 'assistant' for replies).",
                },
                "regex": {
                    "type": "boolean",
                    "default": False,
                    "description": "Treat query as a case-insensitive regular expression.",
                },
                "limit": {"type": "integer", "default": 10, "minimum": 1, "maximum": 50},
            },
            "required": ["query"],
        },
    },
    {
        "name": "list_recent_sessions",
        "description": "List local AI coding sessions across all 16 agents with optional sorting by recent, cost, tokens, or errors, plus pinned/tag filters.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "description": "Optional agent filter."},
                "project": {"type": "string", "description": "Optional project name substring filter."},
                "sort_by": {"type": "string", "enum": ["recent", "cost", "tokens", "errors"], "default": "recent"},
                "since": {"type": "string", "description": "Optional date (YYYY-MM-DD) or window like '7d'."},
                "has_errors": {"type": "boolean", "default": False},
                "pinned_only": {"type": "boolean", "default": False, "description": "Return only pinned/bookmarked sessions."},
                "tag": {"type": "string", "description": "Optional tag filter (e.g. 'incident' or 'architecture')."},
                "limit": {"type": "integer", "default": 15, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "get_session_handoff",
        "description": (
            "Generate a redacted, token-budgeted cross-agent handoff brief (goal, files edited, "
            "commands, errors, latest conclusions) from any indexed session so the current agent "
            "can continue work seamlessly."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {
                    "type": "string",
                    "description": "Full session ID or unique prefix (e.g. 'claude:3ab7' or 'codex:019d').",
                },
                "token_budget": {"type": "integer", "default": 1800, "minimum": 300, "maximum": 8000},
            },
            "required": ["session_id"],
        },
    },
    {
        "name": "get_session_trace",
        "description": "Inspect redacted turns and tool calls of a specific indexed session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string", "description": "Session ID or prefix."},
                "max_turns": {"type": "integer", "default": 25, "minimum": 1, "maximum": 200},
            },
            "required": ["session_id"],
        },
    },
    {
        "name": "get_usage_analytics",
        "description": "Return cross-agent token usage, cache hit ratio, estimated API-equivalent cost, and project hotspots.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "description": "Optional agent filter."},
                "since": {
                    "type": "string",
                    "description": "Optional time window (e.g. '24h', '7d', '30d', or '2026-12-01').",
                },
            },
        },
    },
    {
        "name": "diagnose_session",
        "description": "Analyze a session for retry loops, file thrashing, error bursts, context spikes, and cache efficiency (returns grade A-D + findings).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string", "description": "Session ID or prefix."},
            },
            "required": ["session_id"],
        },
    },
    {
        "name": "blame_file",
        "description": "Answer 'Why did this file change?' by listing every coding session across all agents that edited or read the given file path or filename.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string", "description": "File path or filename substring."},
                "limit": {"type": "integer", "default": 15, "minimum": 1, "maximum": 50},
            },
            "required": ["file"],
        },
    },
    {
        "name": "distill_project_memory",
        "description": "Deterministically distill hotspot files, verified commands, recurring pitfalls, and recent decisions across all agents for a project into AGENTS.md format.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string", "description": "Project name or substring."},
                "max_sessions": {"type": "integer", "default": 30, "minimum": 1, "maximum": 100},
            },
            "required": ["project"],
        },
    },
    {
        "name": "compare_sessions",
        "description": "Compare two coding sessions side by side across agents or models (tokens, cache hit, cost, efficiency grade, and shared vs unique edited files).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "left_id": {"type": "string", "description": "Left session ID or prefix."},
                "right_id": {"type": "string", "description": "Right session ID or prefix."},
            },
            "required": ["left_id", "right_id"],
        },
    },
    {
        "name": "generate_pr_notes",
        "description": "Generate an auto-redacted GitHub PR 'AI Engineering Context & Why' Markdown section from local multi-agent sessions matching given files, branch, or project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of changed file paths in the PR.",
                },
                "branch": {"type": "string", "description": "Optional git branch name."},
                "project": {"type": "string", "description": "Optional project name filter."},
                "collapsible": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "get_work_digest",
        "description": "Generate a deterministic daily standup or weekly engineering digest grouped by project across all 16 coding agents.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "default": 1, "minimum": 1, "maximum": 90},
                "project": {"type": "string", "description": "Optional project name filter."},
                "format": {"type": "string", "enum": ["markdown", "slack", "json"], "default": "markdown"},
            },
        },
    },
    {
        "name": "get_waste_leaderboard",
        "description": "Rank recent sessions by Friction Radar efficiency score and estimated API cost to pinpoint retry loops, file thrashing, and token burn.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "description": "Optional agent filter."},
                "since": {
                    "type": "string",
                    "description": "Optional time window (e.g. '24h', '7d', '30d', or '2026-12-01').",
                },
                "limit": {"type": "integer", "default": 8, "minimum": 1, "maximum": 50},
            },
        },
    },
    {
        "name": "annotate_session",
        "description": "Pin/unpin a session, add or remove tags, or attach a persistent personal note (preserved across future syncs).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string", "description": "Session ID or unique prefix."},
                "pinned": {"type": "boolean", "description": "Set true to pin/bookmark, false to unpin."},
                "add_tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Tags to add (e.g. ['incident', 'architecture']).",
                },
                "remove_tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Tags to remove.",
                },
                "note": {"type": "string", "description": "Optional personal summary note (empty string clears)."},
            },
            "required": ["session_id"],
        },
    },
    {
        "name": "extract_top_prompts",
        "description": "Mine and rank high-signal, auto-redacted user prompts across all 16 coding agents (categorized into bugfix, testing, performance, architecture, security, general).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "description": "Optional agent filter."},
                "project": {"type": "string", "description": "Optional project name substring filter."},
                "since": {"type": "string", "description": "Optional time window (e.g. '7d', '30d')."},
                "category": {
                    "type": "string",
                    "enum": ["bugfix", "testing", "performance", "architecture", "security", "general"],
                },
                "limit": {"type": "integer", "default": 15, "minimum": 1, "maximum": 50},
            },
        },
    },
    {
        "name": "audit_session_secrets",
        "description": "Scan local coding sessions across all 16 agents for plaintext API keys, tokens, and secrets. Returns strictly masked previews only (never exposes raw credentials).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "description": "Optional agent filter."},
                "project": {"type": "string", "description": "Optional project name substring filter."},
                "since": {"type": "string", "description": "Optional time window (e.g. '7d', '30d')."},
                "limit": {"type": "integer", "default": 25, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "search_agent_commands",
        "description": "Search and deduplicate auto-redacted shell commands executed across all 16 coding agents (with run counts, success rates, and latest failing output preview). Ideal for finding verified build/test/deploy commands that worked before.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional substring filter on command, project, or agent."},
                "agent": {"type": "string", "description": "Optional agent filter."},
                "project": {"type": "string", "description": "Optional project name substring filter."},
                "since": {"type": "string", "description": "Optional time window (e.g. '7d', '30d')."},
                "status": {
                    "type": "string",
                    "enum": ["all", "succeeded", "failed"],
                    "description": "Filter by execution outcome.",
                },
                "limit": {"type": "integer", "default": 25, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "get_tool_telemetry",
        "description": "Compute cross-agent tool call volume, category mix (read/write/shell/search/web/other), MCP server rollups, and per-tool failure rates across all 16 coding agents.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "description": "Optional agent filter."},
                "project": {"type": "string", "description": "Optional project name substring filter."},
                "since": {"type": "string", "description": "Optional time window (e.g. '7d', '30d')."},
                "failed_only": {"type": "boolean", "default": False, "description": "Return only tools with errors."},
                "limit": {"type": "integer", "default": 25, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "list_projects",
        "description": "List all indexed coding projects/repositories across all 16 agents with session counts, spend, prompt-cache savings, cache hit rate, error counts, top model, and last-active timestamps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sort_by": {
                    "type": "string",
                    "enum": ["cost", "tokens", "sessions", "recent", "errors", "savings"],
                    "default": "cost",
                },
                "agent": {"type": "string", "description": "Optional agent filter."},
                "since": {"type": "string", "description": "Optional time window (e.g. '7d', '30d')."},
                "limit": {"type": "integer", "default": 25, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "simulate_model_costs",
        "description": "What-If Model Cost Simulator: re-price the user's real token distribution (input, output, cache reads & writes) across frontier and fast models to compute exact dollar deltas.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "models": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional list of model names to compare (defaults to 9 frontier & fast models).",
                },
                "agent": {"type": "string", "description": "Optional agent filter."},
                "project": {"type": "string", "description": "Optional project filter."},
                "since": {"type": "string", "description": "Optional time window (e.g. '7d', '30d')."},
            },
        },
    },
    {
        "name": "generate_telemetry_report",
        "description": "Generate an auto-redacted executive AI coding telemetry report (Markdown or JSON) combining KPIs, Project Portfolio, What-If Model Cost Simulation, Tool & MCP Reliability, and Friction Hotspots.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "description": "Optional agent filter."},
                "project": {"type": "string", "description": "Optional project filter."},
                "since": {"type": "string", "description": "Optional time window (e.g. '7d', '30d')."},
                "format": {"type": "string", "enum": ["markdown", "json"], "default": "markdown"},
            },
        },
    },
]


class McpServer:
    """Minimal, spec-compliant JSON-RPC 2.0 stdio MCP server."""

    def __init__(self, store: SessionStore, *, auto_sync: bool = True) -> None:
        self.store = store
        self.auto_sync = auto_sync
        self._synced = False

    def _ensure_synced(self) -> None:
        if self.auto_sync and not self._synced:
            self.store.sync()
            self._synced = True

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any] | None:
        method = req.get("method")
        req_id = req.get("id")
        params = req.get("params") if isinstance(req.get("params"), dict) else {}

        # Notifications carry no id and expect no response.
        if req_id is None and method in ("notifications/initialized", "notifications/cancelled"):
            return None

        if method == "initialize":
            protocol = str(params.get("protocolVersion") or "2024-11-05")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": protocol,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "session-loom", "version": __version__},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

        if method == "tools/call":
            name = str(params.get("name") or "")
            args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
            try:
                text = self._dispatch_tool(name, args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": text}],
                        "isError": False,
                    },
                }
            except Exception as exc:  # noqa: BLE001
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: {exc}"}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def _dispatch_tool(self, name: str, args: dict[str, Any]) -> str:
        self._ensure_synced()

        if name == "search_sessions":
            query = str(args.get("query") or "").strip()
            if not query:
                raise ValueError("query is required")
            hits = self.store.search(
                query,
                agent=args.get("agent") or None,
                project=args.get("project") or None,
                since=args.get("since") or None,
                role=args.get("role") or None,
                regex=bool(args.get("regex")),
                limit=int(args.get("limit") or 10),
            )
            payload = [
                {**h.to_dict(), "snippet": redact_str(h.snippet), "title": redact_str(h.title)}
                for h in hits
            ]
            return json.dumps({"query": query, "hits": payload}, indent=2, ensure_ascii=False)

        if name == "list_recent_sessions":
            sessions = self.store.list_sessions(
                agent=args.get("agent") or None,
                project=args.get("project") or None,
                sort_by=str(args.get("sort_by") or "recent"),
                since=args.get("since") or None,
                has_errors=bool(args.get("has_errors", False)),
                pinned_only=bool(args.get("pinned_only", False)),
                tag=args.get("tag") or None,
                limit=int(args.get("limit") or 15),
            )
            for s in sessions:
                s["title"] = redact_str(s["title"])
                s["cwd"] = redact_str(s["cwd"])
                s["source_path"] = redact_str(s["source_path"])
            return json.dumps({"sessions": sessions}, indent=2, ensure_ascii=False)

        if name == "get_session_handoff":
            sid = str(args.get("session_id") or "").strip()
            if not sid:
                raise ValueError("session_id is required")
            session = self.store.get_session(sid)
            if session is None:
                raise ValueError(f"Session not found: {sid}")
            return generate_handoff(
                session,
                token_budget=int(args.get("token_budget") or 1800),
                fmt="markdown",
                redact=True,
            )

        if name == "get_session_trace":
            sid = str(args.get("session_id") or "").strip()
            if not sid:
                raise ValueError("session_id is required")
            session = self.store.get_session(sid)
            if session is None:
                raise ValueError(f"Session not found: {sid}")
            max_turns = int(args.get("max_turns") or 25)
            out_turns = []
            for t in session.turns[:max_turns]:
                out_turns.append(
                    {
                        "index": t.index,
                        "role": t.role,
                        "timestamp": t.timestamp,
                        "text": redact_str(t.text)[:1200],
                        "tool_calls": [
                            {
                                "name": tc.name,
                                "kind": tc.kind,
                                "arguments": redact_str(tc.arguments_preview),
                                "is_error": tc.is_error,
                            }
                            for tc in t.tool_calls
                        ],
                    }
                )
            return json.dumps(
                {
                    "session": {
                        "id": session.id,
                        "agent": session.agent,
                        "title": redact_str(session.title),
                        "project": session.project,
                        "turn_count": session.turn_count,
                    },
                    "turns": out_turns,
                },
                indent=2,
                ensure_ascii=False,
            )

        if name == "get_usage_analytics":
            data = compute_analytics(
                self.store,
                agent=args.get("agent") or None,
                since=args.get("since") or None,
            )
            return json.dumps(data, indent=2, ensure_ascii=False)

        if name == "diagnose_session":
            sid = str(args.get("session_id") or "").strip()
            if not sid:
                raise ValueError("session_id is required")
            session = self.store.get_session(sid)
            if session is None:
                raise ValueError(f"Session not found: {sid}")
            return json.dumps(diagnose_session(session), indent=2, ensure_ascii=False)

        if name == "blame_file":
            fquery = str(args.get("file") or "").strip()
            if not fquery:
                raise ValueError("file is required")
            return json.dumps(
                blame_file(self.store, fquery, limit=int(args.get("limit") or 15)),
                indent=2,
                ensure_ascii=False,
            )

        if name == "distill_project_memory":
            proj = str(args.get("project") or "").strip()
            if not proj:
                raise ValueError("project is required")
            return distill_project_memory(
                self.store,
                proj,
                max_sessions=int(args.get("max_sessions") or 30),
                fmt="markdown",
            )

        if name == "compare_sessions":
            lid = str(args.get("left_id") or "").strip()
            rid = str(args.get("right_id") or "").strip()
            if not lid or not rid:
                raise ValueError("left_id and right_id are required")
            left = self.store.get_session(lid)
            right = self.store.get_session(rid)
            if left is None:
                raise ValueError(f"Left session not found: {lid}")
            if right is None:
                raise ValueError(f"Right session not found: {rid}")
            return json.dumps(compare_sessions(left, right), indent=2, ensure_ascii=False)

        if name == "generate_pr_notes":
            raw_files = args.get("files")
            files_list = [str(f) for f in raw_files] if isinstance(raw_files, list) else None
            res = generate_pr_notes(
                self.store,
                files=files_list,
                branch=args.get("branch") or None,
                project=args.get("project") or None,
                collapsible=bool(args.get("collapsible", False)),
            )
            return res["markdown"]

        if name == "get_work_digest":
            dig = build_digest(
                self.store,
                days=int(args.get("days") or 1),
                project=args.get("project") or None,
            )
            return format_digest(dig, fmt=str(args.get("format") or "markdown"))

        if name == "get_waste_leaderboard":
            items = compute_waste_leaderboard(
                self.store,
                agent=args.get("agent") or None,
                since=args.get("since") or None,
                limit=int(args.get("limit") or 8),
            )
            return json.dumps({"hotspots": items}, indent=2, ensure_ascii=False)

        if name == "annotate_session":
            sid = str(args.get("session_id") or "").strip()
            if not sid:
                raise ValueError("session_id is required")
            updated = self.store.set_annotation(
                sid,
                pinned=args.get("pinned"),
                add_tags=args.get("add_tags") if isinstance(args.get("add_tags"), list) else None,
                remove_tags=(
                    args.get("remove_tags") if isinstance(args.get("remove_tags"), list) else None
                ),
                note=args.get("note"),
            )
            return json.dumps(updated, indent=2, ensure_ascii=False)

        if name == "extract_top_prompts":
            items = extract_prompts(
                self.store,
                agent=args.get("agent") or None,
                project=args.get("project") or None,
                since=args.get("since") or None,
                category=args.get("category") or None,
                limit=int(args.get("limit") or 15),
            )
            return json.dumps({"prompts": items}, indent=2, ensure_ascii=False)

        if name == "audit_session_secrets":
            rep = audit_secrets(
                self.store,
                agent=args.get("agent") or None,
                project=args.get("project") or None,
                since=args.get("since") or None,
                limit=int(args.get("limit") or 25),
            )
            return json.dumps(rep, indent=2, ensure_ascii=False)

        if name == "search_agent_commands":
            rep = extract_commands(
                self.store,
                query=args.get("query") or None,
                agent=args.get("agent") or None,
                project=args.get("project") or None,
                since=args.get("since") or None,
                status=args.get("status") or None,
                limit=int(args.get("limit") or 25),
            )
            return json.dumps(rep, indent=2, ensure_ascii=False)

        if name == "get_tool_telemetry":
            rep = compute_tool_telemetry(
                self.store,
                agent=args.get("agent") or None,
                project=args.get("project") or None,
                since=args.get("since") or None,
                failed_only=bool(args.get("failed_only")),
                limit=int(args.get("limit") or 25),
            )
            return json.dumps(rep, indent=2, ensure_ascii=False)

        if name == "list_projects":
            items = list_project_portfolio(
                self.store,
                sort_by=str(args.get("sort_by") or "cost"),
                agent=args.get("agent") or None,
                since=args.get("since") or None,
                limit=int(args.get("limit") or 25),
            )
            return json.dumps({"projects": items}, indent=2, ensure_ascii=False)

        if name == "simulate_model_costs":
            raw_models = args.get("models")
            models_arg = [str(m) for m in raw_models] if isinstance(raw_models, list) else None
            rep = simulate_model_costs(
                self.store,
                models=models_arg,
                agent=args.get("agent") or None,
                project=args.get("project") or None,
                since=args.get("since") or None,
            )
            return json.dumps(rep, indent=2, ensure_ascii=False)

        if name == "generate_telemetry_report":
            data = build_report_data(
                self.store,
                agent=args.get("agent") or None,
                project=args.get("project") or None,
                since=args.get("since") or None,
            )
            if str(args.get("format") or "markdown").lower() == "json":
                return json.dumps(data, indent=2, ensure_ascii=False)
            return render_report_markdown(data)

        raise ValueError(f"Unknown tool: {name}")

    def serve_stdio(
        self,
        stdin: TextIO | None = None,
        stdout: TextIO | None = None,
    ) -> None:
        """Read newline-delimited JSON-RPC messages from stdin and write responses to stdout."""
        in_stream = stdin or sys.stdin
        out_stream = stdout or sys.stdout

        for line in in_stream:
            stripped = line.strip()
            if not stripped or stripped.lower().startswith("content-length:"):
                continue
            try:
                req = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if not isinstance(req, dict):
                continue
            resp = self.handle_request(req)
            if resp is not None:
                out_stream.write(json.dumps(resp, ensure_ascii=False) + "\n")
                out_stream.flush()
