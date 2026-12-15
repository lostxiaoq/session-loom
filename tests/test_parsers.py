"""Tests for all 7 coding-agent parsers and auto-discovery."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from session_loom.parsers import discover_sources, parse_source
from session_loom.parsers.claude import parse_claude_session
from session_loom.parsers.codex import parse_codex_session
from session_loom.parsers.common import derive_title, infer_project_from_paths
from session_loom.parsers.extra import (
    parse_aider_history,
    parse_cline_task,
    parse_continue_session,
    parse_copilot_session,
    parse_cursor_vscdb,
)
from session_loom.parsers.others import (
    parse_antigravity_session,
    parse_gemini_cli_session,
    parse_hermes_db,
    parse_opencode_session,
    parse_pi_session,
)


def _write_jsonl(path: Path, records: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n",
        encoding="utf-8",
    )
    return path


def test_parse_claude_session(tmp_path: Path) -> None:
    f = _write_jsonl(
        tmp_path / "-Users-dev-myapp" / "sess-001.jsonl",
        [
            {"type": "ai-title", "aiTitle": "Fix auth refresh race", "sessionId": "sess-001"},
            {
                "type": "user",
                "sessionId": "sess-001",
                "cwd": "/workspace/myapp",
                "gitBranch": "fix/auth",
                "timestamp": "2026-12-08T10:00:00Z",
                "message": {"role": "user", "content": "Fix token refresh race condition."},
            },
            {
                "type": "assistant",
                "sessionId": "sess-001",
                "timestamp": "2026-12-08T10:00:10Z",
                "message": {
                    "role": "assistant",
                    "model": "claude-sonnet-4-5",
                    "usage": {
                        "input_tokens": 1000,
                        "output_tokens": 250,
                        "cache_read_input_tokens": 4000,
                        "cache_creation_input_tokens": 500,
                    },
                    "content": [
                        {"type": "thinking", "thinking": "Check mutex lock around refresh."},
                        {"type": "text", "text": "Editing auth.py now."},
                        {
                            "type": "tool_use",
                            "id": "tu_1",
                            "name": "Edit",
                            "input": {"file_path": "src/auth.py"},
                        },
                        {
                            "type": "tool_use",
                            "id": "tu_2",
                            "name": "Bash",
                            "input": {"command": "pytest tests/test_auth.py"},
                        },
                    ],
                },
            },
            {
                "type": "user",
                "sessionId": "sess-001",
                "timestamp": "2026-12-08T10:00:15Z",
                "message": {
                    "role": "user",
                    "content": [
                        {"type": "tool_result", "tool_use_id": "tu_1", "content": "OK"},
                        {
                            "type": "tool_result",
                            "tool_use_id": "tu_2",
                            "content": "AssertionError: token expired",
                            "is_error": True,
                        },
                    ],
                },
            },
        ],
    )
    sess = parse_claude_session(f)
    assert sess is not None
    assert sess.id == "claude:sess-001"
    assert sess.title == "Fix auth refresh race"
    assert sess.project == "myapp"
    assert sess.git_branch == "fix/auth"
    assert sess.usage.total_tokens == 5750
    assert sess.files_edited == ["src/auth.py"]
    assert sess.commands_run == ["pytest tests/test_auth.py"]
    assert sess.error_count == 1
    assert sess.turns[1].thinking == "Check mutex lock around refresh."


def test_parse_codex_session(tmp_path: Path) -> None:
    f = _write_jsonl(
        tmp_path / "2026" / "12" / "08" / "rollout-abc.jsonl",
        [
            {
                "type": "session_meta",
                "timestamp": "2026-12-08T11:00:00Z",
                "payload": {"id": "codex-123", "cwd": "/workspace/billing"},
            },
            {
                "type": "turn_context",
                "timestamp": "2026-12-08T11:00:01Z",
                "payload": {"cwd": "/workspace/billing", "model": "gpt-5-codex"},
            },
            {
                "type": "response_item",
                "timestamp": "2026-12-08T11:00:02Z",
                "payload": {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": "Add retry cap in client.ts"}],
                },
            },
            {
                "type": "response_item",
                "timestamp": "2026-12-08T11:00:05Z",
                "payload": {
                    "type": "function_call",
                    "call_id": "c1",
                    "name": "exec_command",
                    "arguments": json.dumps({"command": "bun test"}),
                },
            },
            {
                "type": "response_item",
                "timestamp": "2026-12-08T11:00:06Z",
                "payload": {
                    "type": "function_call_output",
                    "call_id": "c1",
                    "output": "12 pass, 0 fail",
                },
            },
            {
                "type": "response_item",
                "timestamp": "2026-12-08T11:00:08Z",
                "payload": {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "Clamped Retry-After to 60s."}],
                },
            },
            {
                "type": "event_msg",
                "timestamp": "2026-12-08T11:00:09Z",
                "payload": {
                    "type": "token_count",
                    "info": {
                        "total_token_usage": {
                            "input_tokens": 2000,
                            "cached_input_tokens": 8000,
                            "output_tokens": 500,
                            "reasoning_output_tokens": 120,
                        }
                    },
                },
            },
        ],
    )
    sess = parse_codex_session(f)
    assert sess is not None
    assert sess.id == "codex:codex-123"
    assert sess.project == "billing"
    assert sess.model == "gpt-5-codex"
    assert sess.usage.cache_read_tokens == 8000
    assert sess.commands_run == ["bun test"]
    assert sess.turn_count == 2


def test_parse_antigravity_gemini_pi_opencode_hermes(tmp_path: Path) -> None:
    # Antigravity
    agy_f = _write_jsonl(
        tmp_path / "conv-42" / ".system_generated" / "logs" / "transcript.jsonl",
        [
            {"type": "USER_INPUT", "created_at": "2026-12-08T12:00:00Z", "content": "检查构建脚本"},
            {
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-08T12:00:05Z",
                "model": "gemini-3-pro",
                "input_tokens": 1200,
                "cache_read_tokens": 5000,
                "output_tokens": 300,
                "thinking": "Read Makefile",
                "tool_calls": [
                    {"name": "read_file", "args": {"Path": '"/repo/Makefile"'}},
                    {"name": "run_command", "args": {"CommandLine": '"pytest -q"'}},
                ],
            },
            {"type": "GENERIC", "created_at": "2026-12-08T12:00:06Z", "content": "all: build test"},
        ],
    )
    agy = parse_antigravity_session(agy_f)
    assert agy is not None
    assert agy.id == "antigravity:conv-42"
    assert agy.files_read == ["/repo/Makefile"]
    assert agy.commands_run == ["pytest -q"]
    assert agy.usage.cache_read_tokens == 5000

    # Gemini CLI
    gem_f = _write_jsonl(
        tmp_path / "chats" / "session-1.jsonl",
        [
            {"sessionId": "gem-1", "startTime": "2026-12-08T13:00:00Z"},
            {"type": "user", "timestamp": "2026-12-08T13:00:01Z", "content": [{"text": "Explain FTS5"}]},
            {
                "type": "gemini",
                "timestamp": "2026-12-08T13:00:04Z",
                "model": "gemini-2.5-pro",
                "content": "FTS5 uses an inverted index.",
                "tokens": {"input": 500, "output": 120, "cached": 1000, "thoughts": 80},
            },
        ],
    )
    gem = parse_gemini_cli_session(gem_f)
    assert gem is not None
    assert gem.id == "gemini:gem-1"
    assert gem.usage.total_tokens == 1620

    # Pi
    pi_f = _write_jsonl(
        tmp_path / "sessions" / "p1.jsonl",
        [
            {"type": "session", "id": "pi-7", "cwd": "/repo/fastmcp", "timestamp": "2026-12-08T14:00:00Z"},
            {"type": "session_info", "name": "Fix OpenAPI refs"},
            {"type": "model_change", "modelId": "deepseek-r1"},
            {
                "type": "message",
                "timestamp": "2026-12-08T14:00:02Z",
                "message": {"role": "user", "content": [{"type": "text", "text": "Fix $ref chains"}]},
            },
            {
                "type": "message",
                "timestamp": "2026-12-08T14:00:05Z",
                "message": {
                    "role": "assistant",
                    "model": "deepseek-r1",
                    "usage": {"input": 600, "output": 200, "cacheRead": 1500, "cacheWrite": 0},
                    "content": [
                        {"type": "text", "text": "Done."},
                        {"type": "toolCall", "id": "tc1", "name": "edit", "arguments": {"path": "src/routes.ts"}},
                    ],
                },
            },
            {
                "type": "message",
                "timestamp": "2026-12-08T14:00:06Z",
                "message": {
                    "role": "toolResult",
                    "toolCallId": "tc1",
                    "content": [{"type": "text", "text": "Applied edit"}],
                    "isError": False,
                },
            },
        ],
    )
    pi = parse_pi_session(pi_f)
    assert pi is not None
    assert pi.id == "pi:pi-7"
    assert pi.title == "Fix OpenAPI refs"
    assert pi.files_edited == ["src/routes.ts"]

    # OpenCode
    oc_f = tmp_path / "opencode" / "ses_9.json"
    oc_f.parent.mkdir(parents=True, exist_ok=True)
    oc_f.write_text(
        json.dumps(
            {
                "id": "ses_9",
                "title": "Add healthz route",
                "directory": "/repo/service",
                "messages": [
                    {"role": "user", "content": "Add /healthz", "timestamp": "2026-12-08T15:00:00Z"},
                    {
                        "role": "assistant",
                        "content": "Added /healthz.",
                        "modelID": "claude-sonnet-4-5",
                        "tokens": {"input": 400, "output": 100, "cache": {"read": 800, "write": 0}},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    oc = parse_opencode_session(oc_f)
    assert oc is not None
    assert oc.id == "opencode:ses_9"
    assert oc.usage.cache_read_tokens == 800

    # Hermes SQLite
    hdb = tmp_path / "state.db"
    conn = sqlite3.connect(hdb)
    conn.executescript(
        """
        CREATE TABLE sessions (
            id TEXT PRIMARY KEY, title TEXT, model TEXT, cwd TEXT, git_branch TEXT,
            started_at TEXT, ended_at TEXT, input_tokens INT, output_tokens INT,
            cache_read_tokens INT, cache_write_tokens INT, reasoning_tokens INT,
            estimated_cost_usd REAL
        );
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT,
            content TEXT, tool_call_id TEXT, tool_calls TEXT, timestamp TEXT, reasoning TEXT
        );
        INSERT INTO sessions VALUES (
            'h-1', 'Triage CI flake', 'glm-5', '/repo/ci', 'main',
            '2026-12-08T16:00:00Z', '2026-12-08T16:05:00Z', 900, 300, 1200, 0, 50, 0.02
        );
        INSERT INTO messages (session_id, role, content, timestamp) VALUES
            ('h-1', 'user', 'Check flaky CI shard', '2026-12-08T16:00:00Z'),
            ('h-1', 'assistant', 'Found unseeded random port.', '2026-12-08T16:02:00Z');
        """
    )
    conn.commit()
    conn.close()
    hermes_list = parse_hermes_db(hdb)
    assert len(hermes_list) == 1
    assert hermes_list[0].id == "hermes:h-1"
    assert hermes_list[0].turn_count == 2


def test_discover_sources_with_custom_home(tmp_path: Path) -> None:
    _write_jsonl(
        tmp_path / ".claude" / "projects" / "-repo" / "s1.jsonl",
        [{"type": "user", "message": {"role": "user", "content": "hi"}}],
    )
    found = list(discover_sources(home=tmp_path))
    assert len(found) == 1
    assert found[0].agent == "claude"
    parsed = parse_source(found[0])
    assert len(parsed) == 1


def test_parse_cursor_cline_and_aider(tmp_path: Path) -> None:
    # Aider
    aider_f = tmp_path / "myproj" / ".aider.chat.history.md"
    aider_f.parent.mkdir(parents=True, exist_ok=True)
    aider_f.write_text(
        "# aider chat started at 2026-12-08 10:00:00\n\n"
        "#### Add pagination to /items\n\n"
        "Implemented cursor pagination in routes.py.\n\n"
        "# aider chat started at 2026-12-08 12:30:00\n\n"
        "#### Fix flake in pagination test\n\n"
        "Sorted keys deterministically.\n",
        encoding="utf-8",
    )
    aider_sessions = parse_aider_history(aider_f)
    assert len(aider_sessions) == 2
    assert aider_sessions[0].agent == "aider"
    assert aider_sessions[0].project == "myproj"
    assert "Add pagination" in aider_sessions[0].title

    # Cline / Roo Code
    cline_dir = tmp_path / "tasks" / "1733600000000"
    cline_dir.mkdir(parents=True, exist_ok=True)
    (cline_dir / "api_conversation_history.json").write_text(
        json.dumps(
            [
                {"role": "user", "content": [{"type": "text", "text": "Refactor websocket reconnect"}]},
                {
                    "role": "assistant",
                    "content": [
                        {"type": "text", "text": "Updating ws.ts"},
                        {"type": "tool_use", "id": "c1", "name": "write_to_file", "input": {"path": "/repo/ws/src/ws.ts"}},
                    ],
                },
                {
                    "role": "user",
                    "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "Saved"}],
                },
            ]
        ),
        encoding="utf-8",
    )
    cline = parse_cline_task(cline_dir)
    assert cline is not None
    assert cline.agent == "cline"
    assert cline.files_edited == ["/repo/ws/src/ws.ts"]

    # Cursor state.vscdb (cursorDiskKV)
    cdb = tmp_path / "state.vscdb"
    conn = sqlite3.connect(cdb)
    conn.execute("CREATE TABLE cursorDiskKV (key TEXT PRIMARY KEY, value TEXT)")
    conn.execute(
        "INSERT INTO cursorDiskKV VALUES (?, ?)",
        (
            "composerData:abc-1",
            json.dumps(
                {
                    "composerId": "abc-1",
                    "name": "Migrate Drizzle schema",
                    "createdAt": 1765200000000,
                    "lastUpdatedAt": 1765200600000,
                    "conversation": [
                        {"type": 1, "text": "Add index on orders.user_id"},
                        {"type": 2, "text": "Added index in schema.ts", "modelName": "claude-sonnet-4-5"},
                    ],
                }
            ),
        ),
    )
    conn.commit()
    conn.close()
    cursor_list = parse_cursor_vscdb(cdb)
    assert len(cursor_list) == 1
    assert cursor_list[0].id == "cursor:abc-1"
    assert cursor_list[0].title == "Migrate Drizzle schema"


def test_title_boilerplate_stripping_and_project_inference() -> None:
    raw = "<session_context>cwd=/tmp\nenv=foo</session_context>\n<recommended_context>auto</recommended_context>\nFix SQLite WAL lock contention"
    assert derive_title(raw) == "Fix SQLite WAL lock contention"

    proj = infer_project_from_paths(
        [
            "/Users/dev/workspace/payment-api/src/locks.py",
            "/Users/dev/workspace/payment-api/tests/test_locks.py",
        ]
    )
    assert proj == "payment-api"


def test_parse_copilot_and_continue_sessions(tmp_path: Path) -> None:
    # VS Code Copilot Chat JSON
    cp_json = tmp_path / "cp1.json"
    cp_json.write_text(
        json.dumps(
            {
                "sessionId": "cp-vs-1",
                "customTitle": "Refactor retry backoff",
                "creationDate": 1765200000000,
                "lastMessageDate": 1765200300000,
                "requests": [
                    {
                        "timestamp": 1765200001000,
                        "modelId": "copilot/claude-sonnet-4",
                        "message": {"text": "Add jitter to exponential backoff in src/retry.ts"},
                        "response": [
                            {"value": "Updated src/retry.ts with full jitter."},
                            {
                                "kind": "toolInvocationSerialized",
                                "toolId": "edit_file",
                                "toolSpecificData": {"filePath": "src/retry.ts"},
                            },
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    cp = parse_copilot_session(cp_json)
    assert cp is not None
    assert cp.id == "copilot:cp-vs-1"
    assert cp.title == "Refactor retry backoff"
    assert cp.files_edited == ["src/retry.ts"]

    # Copilot CLI JSONL
    cp_cli = _write_jsonl(
        tmp_path / "cp-cli-1.jsonl",
        [
            {"type": "user.message", "timestamp": "2026-12-09T10:00:00Z", "data": {"content": "Fix flake in tests"}},
            {
                "type": "assistant.message",
                "timestamp": "2026-12-09T10:00:10Z",
                "data": {"content": "Fixed timer mock", "model": "gpt-5"},
            },
        ],
    )
    cp2 = parse_copilot_session(cp_cli)
    assert cp2 is not None
    assert cp2.agent == "copilot"
    assert cp2.turn_count == 2

    # Continue.dev JSON
    cont_f = tmp_path / "cont-1.json"
    cont_f.write_text(
        json.dumps(
            {
                "sessionId": "cont-99",
                "title": "Optimize SQLite FTS query",
                "workspaceDirectory": "/repo/search-api",
                "history": [
                    {"message": {"role": "user", "content": "Why is FTS5 slow on large tables?"}},
                    {"message": {"role": "assistant", "content": "Use a two-phase CTE joining on rowid."}},
                ],
            }
        ),
        encoding="utf-8",
    )
    cont = parse_continue_session(cont_f)
    assert cont is not None
    assert cont.id == "continue:cont-99"
    assert cont.project == "search-api"
    assert cont.turn_count == 2


def test_discover_and_parse_roo_and_kilo_code(tmp_path: Path) -> None:
    from session_loom.parsers import default_agent_roots, discover_sources, parse_source

    roots = default_agent_roots(tmp_path)
    sample_msgs = [
        {"role": "user", "ts": 1765200000000, "content": "Harden webhook signature verification"},
        {
            "role": "assistant",
            "ts": 1765200010000,
            "content": [
                {"type": "text", "text": "Switched to hmac.compare_digest."},
                {
                    "type": "tool_use",
                    "id": "t1",
                    "name": "write_to_file",
                    "input": {"path": "src/webhooks/verify.py"},
                },
                {"type": "tool_result", "tool_use_id": "t1", "content": "ok"},
            ],
        },
    ]

    for agent_key, tid in (("roo", "roo-task-1"), ("kilo", "kilo-task-7")):
        tdir = roots[agent_key] / tid
        tdir.mkdir(parents=True)
        (tdir / "api_conversation_history.json").write_text(
            json.dumps(sample_msgs), encoding="utf-8"
        )

    sources = list(discover_sources(agents={"roo", "kilo"}, home=tmp_path))
    assert {s.agent for s in sources} == {"roo", "kilo"}
    parsed = [sess for src in sources for sess in parse_source(src)]
    by_agent = {s.agent: s for s in parsed}
    assert by_agent["roo"].id == "roo:roo-task-1"
    assert by_agent["kilo"].id == "kilo:kilo-task-7"
    assert by_agent["roo"].files_edited == ["src/webhooks/verify.py"]
    assert by_agent["kilo"].turn_count == 2


def test_derive_title_strips_real_world_boilerplate_and_scheduled_task_paths() -> None:
    from session_loom.parsers.common import derive_title

    sched = '<scheduled-task name="nightly-audit" file="/Users/alice/.claude/scheduled-tasks/nightly-audit/SKILL.md">run</scheduled-task>'
    title_sched = derive_title(sched)
    assert title_sched == "Scheduled task: nightly-audit"
    assert "/Users/alice" not in title_sched

    bg = "Background (from the session that started this one):\nFix PostgreSQL connection leak in worker pool"
    assert derive_title(bg) == "Fix PostgreSQL connection leak in worker pool"

    agents_md = "# AGENTS.md instructions for /repo\nRefactor cache invalidation"
    assert derive_title(agents_md) == "Refactor cache invalidation"

    files_preamble = "Files mentioned by the user:\nImplement OAuth PKCE flow"
    assert derive_title(files_preamble) == "Implement OAuth PKCE flow"


def test_discover_and_parse_goose_and_crush(tmp_path: Path) -> None:
    from session_loom.parsers import default_agent_roots, discover_sources, parse_source
    from session_loom.parsers.modern import parse_goose_jsonl

    roots = default_agent_roots(tmp_path)

    # 1. Block Goose SQLite (`sessions.db`)
    goose_dir = roots["goose"]
    goose_dir.mkdir(parents=True)
    goose_db = goose_dir / "sessions.db"
    conn = sqlite3.connect(goose_db)
    conn.executescript(
        """
        CREATE TABLE sessions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            session_type TEXT NOT NULL DEFAULT 'user',
            working_dir TEXT NOT NULL DEFAULT '',
            created_at INTEGER NOT NULL,
            updated_at INTEGER NOT NULL
        );
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content_json TEXT NOT NULL,
            created_timestamp INTEGER NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            tokens INTEGER,
            metadata_json TEXT
        );
        """
    )
    conn.execute(
        "INSERT INTO sessions VALUES (?, ?, ?, 'user', ?, ?, ?)",
        ("g-sess-1", "Harden JWT audience check", "", "/workspace/auth-svc", 1765200000, 1765200600),
    )
    conn.execute(
        "INSERT INTO messages (session_id, role, content_json, created_timestamp, tokens, metadata_json) VALUES (?, ?, ?, ?, ?, ?)",
        (
            "g-sess-1",
            "user",
            json.dumps([{"type": "text", "text": "Enforce strict JWT aud validation in src/jwt.py"}]),
            1765200001,
            40,
            None,
        ),
    )
    conn.execute(
        "INSERT INTO messages (session_id, role, content_json, created_timestamp, tokens, metadata_json) VALUES (?, ?, ?, ?, ?, ?)",
        (
            "g-sess-1",
            "assistant",
            json.dumps(
                [
                    {"type": "thinking", "thinking": "Checking jwt.decode call sites."},
                    {"type": "text", "text": "Updating src/jwt.py and running pytest."},
                    {
                        "type": "toolRequest",
                        "id": "call-1",
                        "toolCall": {
                            "status": "success",
                            "value": {
                                "name": "developer__text_editor",
                                "arguments": {"path": "src/jwt.py", "command": "str_replace"},
                            },
                        },
                    },
                ]
            ),
            1765200010,
            180,
            json.dumps({"model": "claude-sonnet-4-5"}),
        ),
    )
    conn.execute(
        "INSERT INTO messages (session_id, role, content_json, created_timestamp, tokens, metadata_json) VALUES (?, ?, ?, ?, ?, ?)",
        (
            "g-sess-1",
            "user",
            json.dumps(
                [
                    {
                        "type": "toolResponse",
                        "id": "call-1",
                        "toolResult": {"status": "success", "value": [{"text": "Updated src/jwt.py"}]},
                    }
                ]
            ),
            1765200012,
            0,
            None,
        ),
    )
    conn.commit()
    conn.close()

    # 2. Block Goose legacy JSONL fallback
    legacy_jsonl = tmp_path / "legacy-goose.jsonl"
    legacy_jsonl.write_text(
        "\n".join(
            [
                json.dumps({"description": "Legacy Goose cleanup", "working_dir": "/workspace/cli"}),
                json.dumps(
                    {"role": "user", "created": 1765100000, "content": [{"type": "text", "text": "Fix CLI exit code"}]}
                ),
                json.dumps(
                    {"role": "assistant", "created": 1765100010, "content": [{"type": "text", "text": "Fixed exit code."}]}
                ),
            ]
        ),
        encoding="utf-8",
    )
    legacy_sess = parse_goose_jsonl(legacy_jsonl)
    assert legacy_sess is not None
    assert legacy_sess.agent == "goose"
    assert legacy_sess.project == "cli"
    assert legacy_sess.title == "Legacy Goose cleanup"

    # 3. Charmbracelet Crush SQLite (`crush.db`)
    crush_db = roots["crush"]
    crush_db.parent.mkdir(parents=True)
    cconn = sqlite3.connect(crush_db)
    cconn.executescript(
        """
        CREATE TABLE sessions (
            id TEXT PRIMARY KEY,
            parent_session_id TEXT,
            title TEXT NOT NULL,
            message_count INTEGER NOT NULL DEFAULT 0,
            prompt_tokens INTEGER NOT NULL DEFAULT 0,
            completion_tokens INTEGER NOT NULL DEFAULT 0,
            cost REAL NOT NULL DEFAULT 0.0,
            updated_at INTEGER NOT NULL,
            created_at INTEGER NOT NULL
        );
        CREATE TABLE messages (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            parts TEXT NOT NULL DEFAULT '[]',
            model TEXT,
            created_at INTEGER NOT NULL
        );
        """
    )
    cconn.execute(
        "INSERT INTO sessions VALUES (?, NULL, ?, 2, 1200, 450, 0.012, ?, ?)",
        ("cr-99", "Add SSE reconnect jitter", 1765210500, 1765210000),
    )
    cconn.execute(
        "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)",
        ("m1", "cr-99", "user", json.dumps([{"type": "text", "data": {"text": "Add jitter to SSE client"}}]), "", 1765210001),
    )
    cconn.execute(
        "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)",
        (
            "m2",
            "cr-99",
            "assistant",
            json.dumps(
                [
                    {"type": "reasoning", "data": {"thinking": "Using full jitter"}},
                    {"type": "text", "data": {"text": "Patched sse.go"}},
                    {
                        "type": "tool_call",
                        "data": {"id": "tc1", "name": "edit", "input": {"file_path": "internal/sse.go"}},
                    },
                ]
            ),
            "claude-sonnet-4-5",
            1765210020,
        ),
    )
    cconn.execute(
        "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)",
        (
            "m3",
            "cr-99",
            "tool",
            json.dumps([{"type": "tool_result", "data": {"tool_call_id": "tc1", "content": "Applied patch", "is_error": False}}]),
            "",
            1765210022,
        ),
    )
    cconn.commit()
    cconn.close()

    sources = list(discover_sources(agents={"goose", "crush"}, home=tmp_path))
    assert {s.agent for s in sources} == {"goose", "crush"}
    parsed = [sess for src in sources for sess in parse_source(src)]
    by_agent = {s.agent: s for s in parsed}

    g = by_agent["goose"]
    assert g.id == "goose:g-sess-1"
    assert g.project == "auth-svc"
    assert g.title == "Harden JWT audience check"
    assert g.model == "claude-sonnet-4-5"
    assert g.files_edited == ["src/jwt.py"]
    assert g.turns[1].tool_calls[0].output_preview == "Updated src/jwt.py"

    c = by_agent["crush"]
    assert c.id == "crush:cr-99"
    assert c.title == "Add SSE reconnect jitter"
    assert c.model == "claude-sonnet-4-5"
    assert c.files_edited == ["internal/sse.go"]
    assert c.usage.input_tokens == 1200
    assert c.turns[1].tool_calls[0].output_preview == "Applied patch"
