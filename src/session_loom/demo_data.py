"""Build the static GitHub Pages interactive demo bundle from rich synthetic sessions."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from .analytics import compute_analytics, compute_waste_leaderboard
from .audit import audit_secrets
from .card import generate_card_svg
from .commands import extract_commands
from .diagnostics import diagnose_session
from .digest import build_digest, format_digest
from .distill import blame_file, distill_project_memory
from .exporter import redact_session_payload
from .handoff import generate_handoff
from .models import Session, TokenUsage, ToolCall, Turn
from .parsers.common import finalize_session
from .pricing import estimate_cache_savings_usd
from .projects import list_project_portfolio
from .prompts import extract_prompts
from .report import build_report_data, render_report_html
from .store import SessionStore
from .tools_telemetry import compute_tool_telemetry
from .ui_template import render_app_html
from .whatif import simulate_model_costs


def build_sample_sessions() -> list[Session]:
    """Six realistic, 100% synthetic multi-agent coding sessions for the zero-install demo."""
    s1 = finalize_session(
        Session(
            id="claude:a91f4c20-8e31-41b2",
            agent="claude",
            source_path="~/.claude/projects/-Users-dev-payment-api/a91f4c20.jsonl",
            title="Fix distributed Redis lock renewal race under clock skew",
            project="payment-api",
            cwd="~/workspace/payment-api",
            git_branch="fix/redis-lock-monotonic",
            model="claude-sonnet-4-5",
            turns=[
                Turn(
                    index=0,
                    role="user",
                    timestamp="2026-12-08T14:10:00Z",
                    text="Our checkout worker occasionally double-charges when NTP jumps backward. Suspect src/locks/redis_lock.py uses time.time() instead of time.monotonic(). Investigate and write a TDD regression test.",
                ),
                Turn(
                    index=1,
                    role="assistant",
                    timestamp="2026-12-08T14:10:18Z",
                    text="Inspecting `src/locks/redis_lock.py` and existing lock tests to confirm how lease expiry is tracked.",
                    thinking="Check whether renew_lease compares wall-clock epoch timestamps against TTL. If NTP steps backward by 5s, the lease appears valid even after Redis expired the key.",
                    model="claude-sonnet-4-5",
                    usage=TokenUsage(input_tokens=4200, output_tokens=620, cache_read_tokens=18400),
                    tool_calls=[
                        ToolCall(
                            name="Read",
                            kind="read",
                            file_path="src/locks/redis_lock.py",
                            arguments_preview="src/locks/redis_lock.py",
                            output_preview="line 48: self._expires_at = time.time() + ttl_seconds",
                        ),
                        ToolCall(
                            name="Bash",
                            kind="shell",
                            command="pytest tests/test_redis_lock.py -q",
                            arguments_preview="pytest tests/test_redis_lock.py -q",
                            output_preview="FAILED tests/test_redis_lock.py::test_clock_skew_expiry - AssertionError: lease still reported valid",
                            is_error=True,
                        ),
                    ],
                ),
                Turn(
                    index=2,
                    role="assistant",
                    timestamp="2026-12-08T14:12:40Z",
                    text="Replaced `time.time()` with `time.monotonic()` for lease deadlines and added a Lua fencing-token guard so expired renewals fail closed. All 42 tests pass (note: test fixture token sk-ant-api03-DemoSecretKey1234567890abcd was auto-redacted on export).",
                    model="claude-sonnet-4-5",
                    usage=TokenUsage(input_tokens=5100, output_tokens=890, cache_read_tokens=22100),
                    tool_calls=[
                        ToolCall(
                            name="Edit",
                            kind="write",
                            file_path="src/locks/redis_lock.py",
                            arguments_preview="src/locks/redis_lock.py",
                            output_preview="Updated lease deadline to time.monotonic() + ttl_seconds",
                        ),
                        ToolCall(
                            name="Edit",
                            kind="write",
                            file_path="tests/test_redis_lock.py",
                            arguments_preview="tests/test_redis_lock.py",
                            output_preview="Added test_clock_skew_expiry regression",
                        ),
                        ToolCall(
                            name="Bash",
                            kind="shell",
                            command="pytest tests/test_redis_lock.py -q",
                            arguments_preview="pytest tests/test_redis_lock.py -q",
                            output_preview="42 passed in 0.64s",
                        ),
                    ],
                ),
            ],
        )
    )

    s2 = finalize_session(
        Session(
            id="codex:019df41b-7c02-71a0",
            agent="codex",
            source_path="~/.codex/sessions/2026/12/08/rollout-019df41b.jsonl",
            title="Handoff from Claude: add Prometheus metric for fencing-token rejections",
            project="payment-api",
            cwd="~/workspace/payment-api",
            git_branch="fix/redis-lock-monotonic",
            model="gpt-5-codex",
            turns=[
                Turn(
                    index=0,
                    role="user",
                    timestamp="2026-12-08T15:02:00Z",
                    text="Continuing from Claude's handoff brief on `src/locks/redis_lock.py`. Add a counter `redis_lock_fencing_rejected_total` and verify metrics endpoint output.",
                ),
                Turn(
                    index=1,
                    role="assistant",
                    timestamp="2026-12-08T15:03:11Z",
                    text="Wired `redis_lock_fencing_rejected_total` in `src/metrics.py` and incremented it inside `RedisLock.renew()` when the Lua script returns `0`.",
                    thinking="Keep cardinality low: label only by lock_namespace, never by order_id.",
                    model="gpt-5-codex",
                    usage=TokenUsage(
                        input_tokens=3800, output_tokens=740, cache_read_tokens=14200, reasoning_tokens=420
                    ),
                    tool_calls=[
                        ToolCall(
                            name="apply_patch",
                            kind="write",
                            file_path="src/metrics.py",
                            arguments_preview="src/metrics.py",
                            output_preview="Added Counter redis_lock_fencing_rejected_total",
                        ),
                        ToolCall(
                            name="apply_patch",
                            kind="write",
                            file_path="src/locks/redis_lock.py",
                            arguments_preview="src/locks/redis_lock.py",
                            output_preview="Increment counter on fencing rejection",
                        ),
                        ToolCall(
                            name="exec_command",
                            kind="shell",
                            command="pytest tests/test_redis_lock.py tests/test_metrics.py",
                            arguments_preview="pytest tests/test_redis_lock.py tests/test_metrics.py",
                            output_preview="59 passed in 0.88s",
                        ),
                    ],
                ),
            ],
        )
    )

    s3 = finalize_session(
        Session(
            id="antigravity:f86aa63c-5661",
            agent="antigravity",
            source_path="~/.gemini/antigravity/brain/f86aa63c/.system_generated/logs/transcript.jsonl",
            title="Fix Bun waitFor real-timer shim parity under frozen Date.now() & performance.now()",
            project="botmux",
            cwd="~/workspace/botmux",
            git_branch="fix/bun-shim-waitfor",
            model="gemini-3-pro",
            turns=[
                Turn(
                    index=0,
                    role="user",
                    timestamp="2026-12-09T09:15:00Z",
                    text="CI bun-test shard timed out at 180s when a suite spies on Date.now() or performance.now(). Align bun-test-shim.ts waitFor with Vitest's getSafeTimers() state machine.",
                ),
                Turn(
                    index=1,
                    role="assistant",
                    timestamp="2026-12-09T09:18:45Z",
                    text="Rewrote the real-timer branch using preload-captured safeSetTimeout/safeSetInterval and Vitest's promiseStatus state machine, with a shared WaitForState for bidirectional fake<->real callback transitions. Both Vitest and Bun pass 43/43 (15/15 stress).",
                    thinking="Bun's jest.useFakeTimers() intercepts even preload-bound setTimeout at the native queue, so fake and real phases must hand off cleanly via a single shared state object.",
                    model="gemini-3-pro",
                    usage=TokenUsage(input_tokens=6900, output_tokens=1420, cache_read_tokens=48000),
                    tool_calls=[
                        ToolCall(
                            name="edit_file",
                            kind="write",
                            file_path="test/bun-test-shim.ts",
                            arguments_preview="test/bun-test-shim.ts",
                            output_preview="Implemented WaitForState + safeTimers state machine",
                        ),
                        ToolCall(
                            name="edit_file",
                            kind="write",
                            file_path="test/bun-shim-parity.test.ts",
                            arguments_preview="test/bun-shim-parity.test.ts",
                            output_preview="Added 5 parity regression tests",
                        ),
                        ToolCall(
                            name="run_command",
                            kind="shell",
                            command="npx vitest run test/bun-shim-parity.test.ts && bun test test/bun-shim-parity.test.ts",
                            arguments_preview="npx vitest run test/bun-shim-parity.test.ts && bun test test/bun-shim-parity.test.ts",
                            output_preview="Vitest: 43 passed | Bun: 43 pass (15/15 stress PASS)",
                        ),
                    ],
                ),
            ],
        )
    )

    s4 = finalize_session(
        Session(
            id="gemini:session-2026-12-07-4ff9",
            agent="gemini",
            source_path="~/.gemini/tmp/chats/session-2026-12-07-4ff9.jsonl",
            title="优化 SQLite FTS5 中文分词检索与跨页游标排序性能（10.8x 提速）",
            project="hermes-lcm",
            cwd="~/workspace/hermes-lcm",
            git_branch="perf/two-stage-fts5",
            model="gemini-2.5-pro",
            turns=[
                Turn(
                    index=0,
                    role="user",
                    timestamp="2026-12-07T11:20:00Z",
                    text="25k 行消息表上执行 FTS5 联合查询非常慢，分析 EXPLAIN QUERY PLAN 并优化为两阶段 CTE，同时保证中文关键词检索不断裂。",
                ),
                Turn(
                    index=1,
                    role="assistant",
                    timestamp="2026-12-07T11:24:10Z",
                    text="改写为 `WITH top AS MATERIALIZED (...) CROSS JOIN messages m ON m.id = top.rowid`，并补齐 `m.store_id DESC` 全序决胜键。25k 行基准查询耗时由 142ms 降至 13.1ms（10.8x 提速）。",
                    thinking="Using +fts.rowid prevents SQLite from pushing the outer ORDER BY into a full table scan before FTS filtering.",
                    model="gemini-2.5-pro",
                    usage=TokenUsage(input_tokens=3100, output_tokens=780, cache_read_tokens=11500, reasoning_tokens=310),
                    tool_calls=[
                        ToolCall(
                            name="edit_file",
                            kind="write",
                            file_path="src/lcm/store.py",
                            arguments_preview="src/lcm/store.py",
                            output_preview="Rewrote MessageStore.search to two-stage FTS5 CTE",
                        ),
                        ToolCall(
                            name="run_shell_command",
                            kind="shell",
                            command="pytest tests/test_lcm_core.py -k search",
                            arguments_preview="pytest tests/test_lcm_core.py -k search",
                            output_preview="73 passed in 0.42s",
                        ),
                    ],
                ),
            ],
        )
    )

    s5 = finalize_session(
        Session(
            id="pi:9c2e8a11-40fb",
            agent="pi",
            source_path="~/.pi/agent/sessions/9c2e8a11.jsonl",
            title="Audit OpenAPI chained $ref resolution for FastMCP route extraction",
            project="fastmcp",
            cwd="~/workspace/fastmcp",
            git_branch="fix/chained-refs",
            model="deepseek-r1",
            turns=[
                Turn(
                    index=0,
                    role="user",
                    timestamp="2026-12-08T18:40:00Z",
                    text="OpenAPI specs with chained $ref -> $ref inside requestBody and parameters silently drop fields in extractRoutes. Trace and fix with cycle protection.",
                ),
                Turn(
                    index=1,
                    role="assistant",
                    timestamp="2026-12-08T18:44:22Z",
                    text="Added `resolveRefDeep()` with a visited-pointer set in `src/openapi/routes.ts`. Verified 603/603 OpenAPI tests pass with zero lint warnings.",
                    model="deepseek-r1",
                    usage=TokenUsage(input_tokens=2900, output_tokens=540, cache_read_tokens=9400, reasoning_tokens=620),
                    tool_calls=[
                        ToolCall(
                            name="edit",
                            kind="write",
                            file_path="src/openapi/routes.ts",
                            arguments_preview="src/openapi/routes.ts",
                            output_preview="Added cycle-safe chained $ref resolver",
                        ),
                        ToolCall(
                            name="bash",
                            kind="shell",
                            command="pnpm vitest run src/openapi/",
                            arguments_preview="pnpm vitest run src/openapi/",
                            output_preview="14 passed (603 tests) in 1.9s",
                        ),
                    ],
                ),
            ],
        )
    )

    s6 = finalize_session(
        Session(
            id="opencode:ses_771b2e",
            agent="opencode",
            source_path="~/.local/share/opencode/storage/session/ses_771b2e.json",
            title="Cap Retry-After HTTP headers to 60s to prevent 32-bit timer overflow",
            project="ovis",
            cwd="~/workspace/ovis",
            git_branch="fix/retry-after-cap",
            model="claude-sonnet-4-5",
            turns=[
                Turn(
                    index=0,
                    role="user",
                    timestamp="2026-12-09T06:12:00Z",
                    text="A misbehaving upstream sent Retry-After: 999999999, overflowing Node/Bun 32-bit setTimeout to 1ms hot-loop. Clamp both delta-seconds and HTTP-date values to 60s.",
                ),
                Turn(
                    index=1,
                    role="assistant",
                    timestamp="2026-12-09T06:15:30Z",
                    text="Exported `SERVICE_RETRY_MAX_MS = 60_000` and `retryAfterDelayMs()` clamping both integer seconds and HTTP-date headers. Verified 147/147 tests + `--rerun-each 10`.",
                    model="claude-sonnet-4-5",
                    usage=TokenUsage(input_tokens=2600, output_tokens=480, cache_read_tokens=10200),
                    tool_calls=[
                        ToolCall(
                            name="edit_file",
                            kind="write",
                            file_path="src/client/account-move.ts",
                            arguments_preview="src/client/account-move.ts",
                            output_preview="Clamped Retry-After delay to SERVICE_RETRY_MAX_MS",
                        ),
                        ToolCall(
                            name="bash",
                            kind="shell",
                            command="bun test test/account-move.test.ts --rerun-each 10",
                            arguments_preview="bun test test/account-move.test.ts --rerun-each 10",
                            output_preview="20 pass, 0 fail",
                        ),
                    ],
                ),
            ],
        )
    )

    return [s3, s6, s2, s1, s5, s4]


def generate_demo_html(output_path: Path) -> Path:
    """Generate the completely self-contained static GitHub Pages demo (`docs/index.html`)."""
    import tempfile

    samples = build_sample_sessions()
    with tempfile.TemporaryDirectory() as tmp, SessionStore(Path(tmp) / "demo.db") as store:
        for s in samples:
            store.upsert_session(s)
        store._conn.commit()
        stats = compute_analytics(store)
        waste = compute_waste_leaderboard(store, limit=6)
        projects = sorted({s.project for s in samples if s.project})
        distills = {p: distill_project_memory(store, p, fmt="markdown") for p in projects}
        all_files = sorted({f for s in samples for f in (s.files_edited + s.files_read)})
        blames = {f: blame_file(store, f) for f in all_files}
        card_dark = generate_card_svg(store, theme="dark")
        card_light = generate_card_svg(store, theme="light")
        dig_7 = build_digest(store, days=7, today=dt.date(2026, 12, 9))
        digest_bundle = {
            "markdown": format_digest(dig_7, fmt="markdown"),
            "slack": format_digest(dig_7, fmt="slack"),
        }
        prompts_bundle = extract_prompts(store, limit=30)
        commands_bundle = extract_commands(store, limit=60)
        tools_bundle = compute_tool_telemetry(store, limit=30)
        projects_bundle = list_project_portfolio(store, sort_by="cost", limit=30)
        whatif_bundle = simulate_model_costs(store)
        report_html = render_report_html(build_report_data(store))
        audit_bundle = audit_secrets(store, limit=25)

    demo_annotations: dict[str, dict[str, Any]] = {
        "claude:a91f4c20-8e31-41b2": {
            "pinned": True,
            "tags": ["redis", "incident"],
            "note": "Root cause: SET NX without fencing token allowed split-brain writes.",
        },
        "codex:019df41b-7c02-71a0": {
            "pinned": False,
            "tags": ["architecture", "handoff"],
            "note": "Clean cross-agent handoff from Claude Code into Codex CLI.",
        },
    }

    redacted_sessions: list[dict[str, Any]] = []
    handoffs: dict[str, dict[str, str]] = {}
    for s in samples:
        payload, _ = redact_session_payload(s, redact=True)
        payload["cache_savings_usd"] = round(estimate_cache_savings_usd(s.model, s.usage), 4)
        payload["diagnostics"] = diagnose_session(s)
        ann = demo_annotations.get(s.id, {})
        payload["pinned"] = bool(ann.get("pinned", False))
        payload["tags"] = list(ann.get("tags", []))
        payload["note"] = str(ann.get("note", ""))
        redacted_sessions.append(payload)
        handoffs[s.id] = {
            "markdown": generate_handoff(s, fmt="markdown", redact=True),
            "xml": generate_handoff(s, fmt="xml", redact=True),
            "json": generate_handoff(s, fmt="json", redact=True),
        }

    html_doc = render_app_html(
        demo_bundle={
            "sessions": redacted_sessions,
            "stats": stats,
            "waste": waste,
            "handoffs": handoffs,
            "distills": distills,
            "blames": blames,
            "card_svg": {"dark": card_dark, "light": card_light},
            "digest": digest_bundle,
            "prompts": prompts_bundle,
            "commands": commands_bundle,
            "tools": tools_bundle,
            "projects": projects_bundle,
            "whatif": whatif_bundle,
            "report_html": report_html,
            "audit": audit_bundle,
            "guard": {
                "at_risk_default_30d": True,
                "effective_days": 30,
                "claude_sessions_total": 94,
                "sessions_expiring_within_7d": 12,
                "oldest_claude_age_days": 28.4,
                "vault_archived_count": 94,
                "recommendation": "Demo preview: run `session-loom guard --fix && session-loom archive` locally to protect transcripts from Claude Code's 30-day auto-purge.",
            },
        }
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_doc, encoding="utf-8")
    return output_path
