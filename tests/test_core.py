"""End-to-end tests for redaction, FTS5+CJK search, handoff, export, MCP server, and Web UI API."""

from __future__ import annotations

import datetime as dt
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from session_loom.analytics import compute_analytics, compute_waste_leaderboard
from session_loom.archive import (
    apply_claude_retention_fix,
    archive_sessions,
    audit_claude_retention,
)
from session_loom.card import generate_card_svg
from session_loom.compare import compare_sessions, format_comparison_markdown
from session_loom.demo_data import build_sample_sessions, generate_demo_html
from session_loom.diagnostics import diagnose_session
from session_loom.digest import build_digest, format_digest
from session_loom.distill import blame_file, distill_project_memory
from session_loom.doctor import format_doctor_text, run_doctor
from session_loom.exporter import export_markdown, export_standalone_html
from session_loom.handoff import generate_handoff
from session_loom.mcp_server import McpServer
from session_loom.models import Session, TokenUsage, ToolCall, Turn
from session_loom.pr_notes import generate_pr_notes
from session_loom.redactor import redact_text
from session_loom.setup_mcp import format_setup_mcp_text, setup_mcp_clients
from session_loom.store import SessionStore
from session_loom.teleport import build_resume_plan
from session_loom.web import make_handler


def test_secret_redactor_catches_common_credentials() -> None:
    sample = (
        "export OPENAI_API_KEY=sk-proj-1234567890abcdefghijklmnop\n"
        "Anthropic: sk-ant-api03-SecretTokenValue1234567890\n"
        "GitHub: ghp_1234567890abcdefghijklmnopqrstuvwx\n"
        "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0In0.sig1234567890\n"
        "DB: https://admin:supersecret@db.internal:5432/app\n"
    )
    res = redact_text(sample, anonymize_home=False)
    assert res.redactions >= 5
    assert "sk-proj-" not in res.text
    assert "sk-ant-" not in res.text
    assert "ghp_" not in res.text
    assert "supersecret" not in res.text
    assert "[REDACTED:" in res.text


def test_store_search_fts5_and_cjk_and_analytics(tmp_path: Path) -> None:
    db = tmp_path / "loom.db"
    with SessionStore(db) as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        # English FTS5 hit
        en_hits = store.search("fencing-token")
        assert len(en_hits) >= 1
        assert any(h.agent in ("claude", "codex") for h in en_hits)

        # CJK Chinese hit via fallback
        zh_hits = store.search("两阶段")
        assert len(zh_hits) == 1
        assert zh_hits[0].agent == "gemini"
        assert "[[两阶段]]" in zh_hits[0].snippet

        # Prefix lookup
        sess = store.get_session("a91f4c20")
        assert sess is not None
        assert sess.id.startswith("claude:a91f4c20")

        # Analytics & Waste Leaderboard
        stats = compute_analytics(store)
        assert stats["total_sessions"] == 6
        assert len(stats["by_agent"]) == 6
        assert stats["usage"]["total_tokens"] > 0

        waste = compute_waste_leaderboard(store, limit=5)
        assert len(waste) == 5
        assert all("grade" in w and "estimated_cost_usd" in w for w in waste)


def test_handoff_formats_and_secret_redaction() -> None:
    s1 = [s for s in build_sample_sessions() if s.agent == "claude"][0]

    md = generate_handoff(s1, token_budget=1200, fmt="markdown", redact=True)
    assert "# Cross-Agent Handoff Brief" in md
    assert "src/locks/redis_lock.py" in md
    assert "sk-ant-api03-DemoSecretKey" not in md
    assert "[REDACTED:ANTHROPIC_KEY]" in md

    xml = generate_handoff(s1, token_budget=1200, fmt="xml", redact=True)
    assert "<session_handoff" in xml
    assert "sk-ant-api03-DemoSecretKey" not in xml

    js = json.loads(generate_handoff(s1, fmt="json", redact=True))
    assert js["source_agent"] == "claude"
    assert "src/locks/redis_lock.py" in js["files_edited"]


def test_standalone_html_export_redacts_and_escapes_script_tags() -> None:
    s1 = [s for s in build_sample_sessions() if s.agent == "claude"][0]
    s1.turns[0].text += " </script><script>alert(1)</script>"
    html_out = export_standalone_html(s1, redact=True)
    assert "sk-ant-api03-DemoSecretKey" not in html_out
    assert "[REDACTED:ANTHROPIC_KEY]" in html_out
    assert "</script><script>alert(1)</script>" not in html_out
    assert "cache_savings_usd" in html_out
    assert 'id="btn-theme"' in html_out
    assert 'id="btn-toggle-details"' in html_out
    assert "https://github.com/lostxiaoq/session-loom" in html_out


def test_mcp_server_protocol_and_tools(tmp_path: Path) -> None:
    with SessionStore(tmp_path / "mcp.db") as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        srv = McpServer(store, auto_sync=False)
        init = srv.handle_request(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}
        )
        assert init is not None and init["result"]["serverInfo"]["name"] == "session-loom"

        listed = srv.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        assert listed is not None
        tool_names = {t["name"] for t in listed["result"]["tools"]}
        assert {
            "search_sessions",
            "list_recent_sessions",
            "get_session_handoff",
            "get_session_trace",
            "get_usage_analytics",
            "diagnose_session",
            "blame_file",
            "distill_project_memory",
            "compare_sessions",
            "generate_pr_notes",
            "get_work_digest",
            "get_waste_leaderboard",
            "annotate_session",
            "extract_top_prompts",
            "audit_session_secrets",
        } <= tool_names

        search_res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "search_sessions", "arguments": {"query": "monotonic"}},
            }
        )
        assert search_res is not None and not search_res["result"]["isError"]
        data = json.loads(search_res["result"]["content"][0]["text"])
        assert len(data["hits"]) >= 1

        ho_res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "get_session_handoff", "arguments": {"session_id": "a91f4c20"}},
            }
        )
        assert ho_res is not None and not ho_res["result"]["isError"]
        assert "[REDACTED:ANTHROPIC_KEY]" in ho_res["result"]["content"][0]["text"]

        diag_res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "diagnose_session", "arguments": {"session_id": "a91f4c20"}},
            }
        )
        assert diag_res is not None and not diag_res["result"]["isError"]
        diag_json = json.loads(diag_res["result"]["content"][0]["text"])
        assert diag_json["grade"] in ("A", "B", "C", "D")

        blame_res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "blame_file", "arguments": {"file": "redis_lock.py"}},
            }
        )
        assert blame_res is not None and not blame_res["result"]["isError"]
        blame_json = json.loads(blame_res["result"]["content"][0]["text"])
        assert blame_json["total_matches"] == 2
        assert {m["agent"] for m in blame_json["matches"]} == {"claude", "codex"}

        distill_res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "distill_project_memory", "arguments": {"project": "payment-api"}},
            }
        )
        assert distill_res is not None and not distill_res["result"]["isError"]
        distill_md = distill_res["result"]["content"][0]["text"]
        assert "Distilled Project Memory" in distill_md
        assert "redis_lock.py" in distill_md

        ann_res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {
                    "name": "annotate_session",
                    "arguments": {
                        "session_id": "a91f4c20",
                        "pinned": True,
                        "add_tags": ["incident", "#Redis"],
                        "note": "Fencing token decision",
                    },
                },
            }
        )
        assert ann_res is not None and not ann_res["result"]["isError"]
        ann_data = json.loads(ann_res["result"]["content"][0]["text"])
        assert ann_data["pinned"] is True
        assert ann_data["tags"] == ["incident", "redis"]
        assert ann_data["note"] == "Fencing token decision"

        pinned_res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/call",
                "params": {
                    "name": "list_recent_sessions",
                    "arguments": {"pinned_only": True, "tag": "redis"},
                },
            }
        )
        assert pinned_res is not None and not pinned_res["result"]["isError"]
        pinned_items = json.loads(pinned_res["result"]["content"][0]["text"])["sessions"]
        assert len(pinned_items) == 1
        assert pinned_items[0]["id"].startswith("claude:a91f4c20")

        prompts_res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {"name": "extract_top_prompts", "arguments": {"limit": 10}},
            }
        )
        assert prompts_res is not None and not prompts_res["result"]["isError"]
        prompts_list = json.loads(prompts_res["result"]["content"][0]["text"])["prompts"]
        assert len(prompts_list) >= 4
        assert all("sk-ant-api03-DemoSecretKey" not in p["prompt"] for p in prompts_list)

        audit_res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "audit_session_secrets", "arguments": {"limit": 10}},
            }
        )
        assert audit_res is not None and not audit_res["result"]["isError"]
        audit_text = audit_res["result"]["content"][0]["text"]
        audit_data = json.loads(audit_text)
        assert audit_data["total_findings"] >= 1
        assert "sk-ant-api03-DemoSecretKey" not in audit_text


def test_archive_vault_and_claude_retention_guard(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    vault = tmp_path / "vault"
    with SessionStore(tmp_path / "arch.db") as store:
        for s in build_sample_sessions():
            # Simulate a 27-day-old Claude transcript nearing 30-day purge
            if s.agent == "claude":
                s.file_mtime = 1_700_000_000.0
            store.upsert_session(s)
        store._conn.commit()

        # 27 days after mtime -> within 7d of 30d purge
        audit_before = audit_claude_retention(
            store, home=fake_home, vault_dir=vault, now=1_700_000_000.0 + 27 * 86400
        )
        assert audit_before.at_risk_default_30d is True
        assert audit_before.sessions_expiring_within_7d == 1

        # Archive to vault (first run creates, second run skips unchanged)
        rep1 = archive_sessions(store, vault_dir=vault)
        assert rep1["archived_new"] == 6
        rep2 = archive_sessions(store, vault_dir=vault)
        assert rep2["unchanged"] == 6

        # Apply retention fix without clobbering existing settings
        settings = fake_home / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(json.dumps({"theme": "dark"}), encoding="utf-8")
        apply_claude_retention_fix(home=fake_home, days=3650)
        saved = json.loads(settings.read_text(encoding="utf-8"))
        assert saved["theme"] == "dark"
        assert saved["cleanupPeriodDays"] == 3650

        audit_after = audit_claude_retention(
            store, home=fake_home, vault_dir=vault, now=1_700_000_000.0 + 27 * 86400
        )
        assert audit_after.at_risk_default_30d is False
        assert audit_after.vault_archived_count == 6


def test_blame_file_and_distill_project_memory(tmp_path: Path) -> None:
    with SessionStore(tmp_path / "bd.db") as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        blamed = blame_file(store, "redis_lock.py")
        assert blamed["total_matches"] == 2
        assert {m["agent"] for m in blamed["matches"]} == {"claude", "codex"}

        distilled = distill_project_memory(store, "payment-api")
        assert "src/locks/redis_lock.py" in distilled
        assert "pytest tests/test_redis_lock.py" in distilled
        assert "sk-ant-api03-DemoSecretKey" not in distilled


def test_compare_sessions_and_markdown_export() -> None:
    samples = build_sample_sessions()
    claude_s = [s for s in samples if s.agent == "claude"][0]
    codex_s = [s for s in samples if s.agent == "codex"][0]

    comp = compare_sessions(claude_s, codex_s)
    assert comp["left"]["agent"] == "claude"
    assert comp["right"]["agent"] == "codex"
    assert "src/locks/redis_lock.py" in comp["files"]["shared_edited"]
    assert "src/metrics.py" in comp["files"]["only_right_edited"]

    md_table = format_comparison_markdown(comp)
    assert "# Cross-Agent Session Comparison" in md_table
    assert "src/locks/redis_lock.py" in md_table

    md_export = export_markdown(claude_s, redact=True)
    assert md_export.startswith("---\n")
    assert "sk-ant-api03-DemoSecretKey" not in md_export
    assert "[REDACTED:ANTHROPIC_KEY]" in md_export


def test_diagnostics_detects_retry_loop_thrashing_and_low_cache() -> None:
    noisy = Session(
        id="claude:noisy-1",
        agent="claude",
        source_path="/tmp/noisy.jsonl",
        usage=TokenUsage(input_tokens=50_000, output_tokens=5_000, cache_read_tokens=2_000),
        turns=[
            Turn(
                index=i,
                role="assistant",
                tool_calls=[
                    ToolCall(name="Bash", kind="shell", command="pytest -q", is_error=True),
                    ToolCall(name="Edit", kind="write", file_path="src/app.py"),
                ],
            )
            for i in range(5)
        ],
    )
    res = diagnose_session(noisy)
    codes = {f["code"] for f in res["findings"]}
    assert "RETRY_LOOP_CMD" in codes
    assert "FILE_THRASHING" in codes
    assert "ERROR_BURST" in codes
    assert "LOW_CACHE_HIT" in codes
    assert res["grade"] in ("C", "D")


def test_work_digest_markdown_and_slack(tmp_path: Path) -> None:
    with SessionStore(tmp_path / "dig.db") as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        dig = build_digest(store, days=7, today=dt.date(2026, 12, 9))
        assert dig["total_sessions"] == 6
        assert any(p["project"] == "payment-api" for p in dig["projects"])

        md = format_digest(dig, fmt="markdown")
        assert "Engineering Digest (Last 7 Days)" in md
        assert "payment-api" in md

        slack = format_digest(dig, fmt="slack")
        assert "*Engineering Digest (Last 7 Days)*" in slack


def test_pr_notes_synthesizes_multi_agent_why_and_redacts(tmp_path: Path) -> None:
    with SessionStore(tmp_path / "pr.db") as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        res = generate_pr_notes(
            store,
            files=["src/locks/redis_lock.py", "src/metrics.py"],
            branch="fix/redis-lock-monotonic",
            collapsible=True,
        )
        assert res["matched_sessions"] == 2
        assert set(res["agents"].keys()) == {"claude", "codex"}
        assert "src/locks/redis_lock.py" in res["files_covered"]
        md = res["markdown"]
        assert "<details>" in md
        assert "Why These Files Changed" in md
        assert "pytest tests/test_redis_lock.py" in md
        assert "sk-ant-api03-DemoSecretKey" not in md


def test_setup_mcp_dry_run_and_apply_preserves_existing_configs(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    (fake_home / ".claude").mkdir(parents=True)
    (fake_home / ".codex").mkdir(parents=True)
    claude_cfg = fake_home / ".claude.json"
    claude_cfg.write_text(json.dumps({"theme": "dark", "mcpServers": {"other": {"command": "echo"}}}), encoding="utf-8")
    codex_cfg = fake_home / ".codex" / "config.toml"
    codex_cfg.write_text('model = "gpt-5-codex"\n', encoding="utf-8")

    dry = setup_mcp_clients(home=fake_home, apply=False, command_override=("session-loom", ["mcp"]))
    assert any(r["client"] == "claude" and r["status"] == "would_configure" for r in dry["results"])
    assert any(r["client"] == "codex" and r["status"] == "would_configure" for r in dry["results"])
    assert "DRY-RUN" in format_setup_mcp_text(dry)

    applied = setup_mcp_clients(home=fake_home, apply=True, command_override=("session-loom", ["mcp"]))
    assert all(r["status"] == "configured" for r in applied["results"])
    saved_claude = json.loads(claude_cfg.read_text(encoding="utf-8"))
    assert saved_claude["theme"] == "dark"
    assert "other" in saved_claude["mcpServers"]
    assert saved_claude["mcpServers"]["session-loom"]["command"] == "session-loom"
    assert (fake_home / ".claude.json.session-loom.bak").exists()

    saved_codex = codex_cfg.read_text(encoding="utf-8")
    assert 'model = "gpt-5-codex"' in saved_codex
    assert '[mcp_servers."session-loom"]' in saved_codex

    # Second run is idempotent
    again = setup_mcp_clients(home=fake_home, apply=True, command_override=("session-loom", ["mcp"]))
    assert all(r["status"] == "already_configured" for r in again["results"])


def test_card_svg_generates_valid_xml_in_dark_and_light_and_redacts(tmp_path: Path) -> None:
    import xml.etree.ElementTree as ET

    with SessionStore(tmp_path / "card.db") as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        dark_svg = generate_card_svg(store, theme="dark", title="Team Wrap sk-ant-api03-Secret1234567890abcd")
        light_svg = generate_card_svg(store, theme="light", days=365)

        root_dark = ET.fromstring(dark_svg)
        root_light = ET.fromstring(light_svg)
        assert root_dark.attrib["viewBox"] == "0 0 1200 630"
        assert root_light.attrib["viewBox"] == "0 0 1200 630"
        assert "sk-ant-api03-Secret1234567890abcd" not in dark_svg
        assert "[REDACTED:ANTHROPIC_KEY]" in dark_svg
        assert "github.com/lostxiaoq/session-loom" in dark_svg
        assert "payment-api" in dark_svg


def test_resume_native_and_cross_agent_teleport() -> None:
    samples = build_sample_sessions()
    claude_s = [s for s in samples if s.agent == "claude"][0]
    codex_s = [s for s in samples if s.agent == "codex"][0]

    nat_claude = build_resume_plan(claude_s)
    assert nat_claude["mode"] == "native"
    assert nat_claude["argv"] == ["claude", "--resume", "a91f4c20-8e31-41b2"]

    nat_codex = build_resume_plan(codex_s)
    assert nat_codex["mode"] == "native"
    assert nat_codex["argv"] == ["codex", "resume", "019df41b-7c02-71a0"]

    tele = build_resume_plan(claude_s, into="codex", token_budget=1200)
    assert tele["mode"] == "teleport"
    assert tele["target_agent"] == "codex"
    assert tele["command"].startswith("codex ")
    assert "[REDACTED:ANTHROPIC_KEY]" in tele["handoff"]
    assert "sk-ant-api03-DemoSecretKey" not in tele["handoff"]


def test_doctor_reports_agents_db_vault_and_retention(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    claude_dir = fake_home / ".claude" / "projects" / "demo-proj"
    claude_dir.mkdir(parents=True, exist_ok=True)
    (claude_dir / "sess1.jsonl").write_text('{"type":"user","message":{"content":"hi"}}\n', encoding="utf-8")
    vault = tmp_path / "vault"

    with SessionStore(tmp_path / "doc.db") as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        rep = run_doctor(store, home=fake_home, vault_dir=vault)
        assert rep["version"]
        assert "claude" in rep["detected_agents"]
        assert len(rep["agents"]) == 16
        rep_mb = {**rep, "db_size_bytes": 195 * 1024 * 1024}
        assert "(195.0 MB)" in format_doctor_text(rep_mb)
        assert rep["db_size_bytes"] > 0
        assert rep["claude_retention"]["at_risk_default_30d"] is True

        txt = format_doctor_text(rep)
        assert "session-loom doctor" in txt
        assert "Claude Code Retention Shield:" in txt


def test_web_ui_server_endpoints_and_demo_generator(tmp_path: Path) -> None:
    demo_out = generate_demo_html(tmp_path / "docs" / "index.html")
    demo_html = demo_out.read_text(encoding="utf-8")
    assert "loom-demo-bundle" in demo_html
    assert "sk-ant-api03-DemoSecretKey" not in demo_html

    with SessionStore(tmp_path / "web.db") as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
                assert r.status == 200
                assert b"session-loom" in r.read()

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/sessions", timeout=5) as r:
                items = json.loads(r.read().decode("utf-8"))
                assert len(items) == 6

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/search?q=Retry-After", timeout=5) as r:
                hits = json.loads(r.read().decode("utf-8"))
                assert len(hits) >= 1
                assert all(h["agent"] == "opencode" for h in hits)

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/sessions/claude:a91f4c20-8e31-41b2/handoff?format=markdown",
                timeout=5,
            ) as r:
                ho = json.loads(r.read().decode("utf-8"))
                assert "[REDACTED:ANTHROPIC_KEY]" in ho["handoff"]

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/sessions/claude:a91f4c20-8e31-41b2/export",
                timeout=5,
            ) as r:
                exported = r.read().decode("utf-8")
                assert "session-loom replay" in exported
                assert "sk-ant-api03-DemoSecretKey" not in exported

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/stats", timeout=5) as r:
                stats = json.loads(r.read().decode("utf-8"))
                assert stats["total_sessions"] == 6

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/waste?limit=3", timeout=5) as r:
                waste = json.loads(r.read().decode("utf-8"))
                assert len(waste) == 3
                assert "grade" in waste[0]

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/doctor", timeout=5) as r:
                doc = json.loads(r.read().decode("utf-8"))
                assert len(doc["agents"]) == 16
                assert "claude_retention" in doc

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/digest?days=7&today=2026-12-09&format=markdown",
                timeout=5,
            ) as r:
                dig = json.loads(r.read().decode("utf-8"))
                assert dig["total_sessions"] == 6
                assert "payment-api" in dig["formatted"]

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/card.svg?theme=dark", timeout=5) as r:
                assert r.headers.get_content_type() == "image/svg+xml"
                svg_body = r.read().decode("utf-8")
                assert svg_body.startswith("<svg ")
                assert "viewBox=\"0 0 1200 630\"" in svg_body

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/compare?left=claude:a91f4c20-8e31-41b2&right=codex:019df41b-7c02-71a0",
                timeout=5,
            ) as r:
                cmp_res = json.loads(r.read().decode("utf-8"))
                assert cmp_res["left"]["agent"] == "claude"
                assert cmp_res["right"]["agent"] == "codex"
                assert "src/locks/redis_lock.py" in cmp_res["files"]["shared_edited"]

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/sessions/claude:a91f4c20-8e31-41b2/export?format=markdown",
                timeout=5,
            ) as r:
                md_out = r.read().decode("utf-8")
                assert md_out.startswith("---\n")
                assert "sk-ant-api03-DemoSecretKey" not in md_out
                assert "[REDACTED:ANTHROPIC_KEY]" in md_out

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/sessions?has_errors=1&since=2026-12-08T00:00:00Z&sort=errors",
                timeout=5,
            ) as r:
                err_sessions = json.loads(r.read().decode("utf-8"))
                assert err_sessions
                assert all(s["error_count"] > 0 for s in err_sessions)
                assert all(s["updated_at"] >= "2026-12-08T00:00:00Z" for s in err_sessions)

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/search?q=redis&since=2026-12-07T00:00:00Z",
                timeout=5,
            ) as r:
                hits_all = json.loads(r.read().decode("utf-8"))
                assert hits_all

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/search?q=redis&since=2026-12-09T23:59:59Z",
                timeout=5,
            ) as r:
                hits_none = json.loads(r.read().decode("utf-8"))
                assert hits_none == []

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
                html = r.read().decode("utf-8")
                assert "btn-errors-only" in html
                assert "since-select" in html
                assert "wf-bar" in html
                assert "data-copy-turn" in html
                assert "data-an-since" in html
                assert "btn-open-local" in html
                assert "renderDailyTrend" in html
                assert "btn-open-pr-notes" in html
                assert "btn-install-local" in html
                assert "renderTurnMarkdown" in html
                assert "project-select" in html
                assert "turn-find-input" in html
                assert "btn-pinned-only" in html
                assert "btn-tag-filter" in html
                assert "btn-cmd-palette" in html
                assert "cmd-palette" in html
                assert "btn-prompts" in html
                assert "prompts-modal" in html
                assert "budget-limit-input" in html
                assert "btn-pin-session" in html
                assert "tag-add-input" in html
                assert "session-note-input" in html

            # Annotate via POST /api/sessions/<id>/annotate & verify persistence across re-upsert
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/sessions/claude:a91f4c20-8e31-41b2/annotate",
                data=json.dumps(
                    {
                        "pinned": True,
                        "add_tags": ["Incident", "redis-lock"],
                        "note": "Key root cause verified",
                    }
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as r:
                ann = json.loads(r.read().decode("utf-8"))
                assert ann["pinned"] is True
                assert ann["tags"] == ["incident", "redis-lock"]
                assert ann["note"] == "Key root cause verified"

            # Re-upsert session (simulating sync) — annotations MUST survive!
            claude_sample = [s for s in build_sample_sessions() if s.agent == "claude"][0]
            store.upsert_session(claude_sample)
            store._conn.commit()

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/sessions?pinned=1&tag=redis-lock",
                timeout=5,
            ) as r:
                pinned_list = json.loads(r.read().decode("utf-8"))
                assert len(pinned_list) == 1
                assert pinned_list[0]["pinned"] is True
                assert "redis-lock" in pinned_list[0]["tags"]

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/tags", timeout=5) as r:
                tags_resp = json.loads(r.read().decode("utf-8"))
                assert any(t["tag"] == "redis-lock" and t["count"] == 1 for t in tags_resp)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/prompts?limit=10", timeout=5) as r:
                prompts_resp = json.loads(r.read().decode("utf-8"))
                assert len(prompts_resp) >= 4
                assert all("category" in p and "prompt" in p for p in prompts_resp)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/audit", timeout=5) as r:
                raw_audit = r.read().decode("utf-8")
                audit_resp = json.loads(raw_audit)
                assert audit_resp["total_findings"] >= 1
                assert "sk-ant-api03-DemoSecretKey" not in raw_audit

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/sessions/claude:a91f4c20-8e31-41b2",
                timeout=5,
            ) as r:
                detail_resp = json.loads(r.read().decode("utf-8"))
                assert detail_resp["pinned"] is True
                assert detail_resp["note"] == "Key root cause verified"

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/sessions/claude:a91f4c20-8e31-41b2/export?format=json",
                timeout=5,
            ) as r:
                js_out = json.loads(r.read().decode("utf-8"))
                assert js_out["schema"] == "session-loom/v1"
                assert js_out["secrets_redacted"] >= 1
                assert "sk-ant-api03-DemoSecretKey" not in json.dumps(js_out)

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/sessions/claude:a91f4c20-8e31-41b2/pr-notes?collapsible=1",
                timeout=5,
            ) as r:
                prn = json.loads(r.read().decode("utf-8"))
                assert "<details>" in prn["markdown"]
                assert "redis_lock.py" in prn["markdown"]

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/stats?since=2026-12-09T00:00:00Z",
                timeout=5,
            ) as r:
                recent_stats = json.loads(r.read().decode("utf-8"))
                assert recent_stats["total_sessions"] == 2

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/waste?since=2026-12-09T23:59:59Z",
                timeout=5,
            ) as r:
                empty_waste = json.loads(r.read().decode("utf-8"))
                assert empty_waste == []
        finally:
            server.shutdown()
            server.server_close()


def test_git_hooks_install_preserves_existing_and_uninstalls_cleanly(tmp_path: Path) -> None:
    import subprocess

    from session_loom.hooks import git_hooks_status, install_git_hooks, uninstall_git_hooks

    repo = tmp_path / "demo-repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    hooks_dir = repo / ".git" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    pc_hook = hooks_dir / "post-commit"
    pc_hook.write_text("#!/bin/sh\necho custom-hook\n", encoding="utf-8")

    # Dry-run leaves file untouched
    dry = install_git_hooks(repo, post_commit=True, prepare_commit_msg=True, dry_run=True)
    assert dry["in_git_repo"] is True
    assert dry["results"][0]["status"] == "would_installed"
    assert "session-loom" not in pc_hook.read_text(encoding="utf-8")

    # Apply preserves custom hook & creates backup
    res = install_git_hooks(repo, post_commit=True, prepare_commit_msg=True, dry_run=False)
    assert [r["status"] for r in res["results"]] == ["installed", "installed"]
    pc_txt = pc_hook.read_text(encoding="utf-8")
    assert "echo custom-hook" in pc_txt
    assert "session-loom archive" in pc_txt
    assert (hooks_dir / "post-commit.session-loom.bak").exists()
    assert (hooks_dir / "prepare-commit-msg").exists()

    # Idempotent re-install
    again = install_git_hooks(repo, post_commit=True, prepare_commit_msg=True)
    assert [r["status"] for r in again["results"]] == ["already_installed", "already_installed"]

    st = git_hooks_status(repo)
    assert all(h["installed"] for h in st["hooks"])

    # Uninstall removes only our block from post-commit (keeps custom hook) and deletes prepare-commit-msg
    un = uninstall_git_hooks(repo)
    by_name = {r["hook"]: r["status"] for r in un["results"]}
    assert by_name["post-commit"] == "removed_block"
    assert by_name["prepare-commit-msg"] == "removed_file"
    assert "echo custom-hook" in pc_hook.read_text(encoding="utf-8")
    assert "session-loom" not in pc_hook.read_text(encoding="utf-8")
    assert not (hooks_dir / "prepare-commit-msg").exists()


def test_secret_audit_filters_code_expressions_and_prompts_skips_compaction_summaries(
    tmp_path: Path,
) -> None:
    from session_loom.models import Session, Turn
    from session_loom.parsers.common import finalize_session
    from session_loom.prompts import extract_prompts
    from session_loom.redactor import scan_secrets

    # Code assignments & placeholders must NOT trigger false-positive ENV_SECRET findings
    noisy_code = "\n".join(
        [
            "API_KEY = self.client_token",
            "AUTH_TOKEN = reply.access_token",
            "SECRET_PATTERN = re.compile(r'foo')",
            "DB_PASSWORD = secrets.token_hex(24)",
            "API_TOKEN = ${MY_API_TOKEN}",
            "API_SECRET = your_example_secret_here",
            "URL = https://user:password@example.com/db",
        ]
    )
    assert scan_secrets(noisy_code) == []

    # Real keys and real Bearer tokens MUST still be caught and masked
    real_blob = (
        "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.realTokenValue123456\n"
        "OPENAI_KEY=sk-proj-RealKeyValue1234567890abcdef\n"
    )
    hits = scan_secrets(real_blob)
    assert {h["kind"] for h in hits} >= {"BEARER_TOKEN", "OPENAI_KEY"}
    assert all("RealKeyValue1234567890abcdef" not in h["masked"] for h in hits)

    # Prompt extractor must skip Claude Code auto-compaction summaries & bare file paths
    with SessionStore(tmp_path / "pr_clean.db") as store:
        s = finalize_session(
            Session(
                id="claude:compaction-test",
                agent="claude",
                source_path="/tmp/c.jsonl",
                project="app",
                updated_at="2026-12-16T12:00:00Z",
                turns=[
                    Turn(
                        index=0,
                        role="user",
                        timestamp="2026-12-16T12:00:00Z",
                        text="This session is being continued from a previous conversation that ran out of context. Summary follows...",
                    ),
                    Turn(
                        index=1,
                        role="user",
                        timestamp="2026-12-16T12:01:00Z",
                        text="~/Documents/Obsidian/Prompts/my-very-long-note-file-path.md",
                    ),
                    Turn(
                        index=2,
                        role="user",
                        timestamp="2026-12-16T12:02:00Z",
                        text="Refactor the SQLite FTS5 query builder to support CJK substring fallback without breaking pagination.",
                    ),
                ],
            )
        )
        store.upsert_session(s)
        store._conn.commit()
        prompts = extract_prompts(store, limit=10)
        assert len(prompts) == 1
        assert "SQLite FTS5" in prompts[0]["prompt"]


def test_cache_savings_and_model_spend_breakdown(tmp_path: Path) -> None:
    from session_loom.analytics import compute_analytics
    from session_loom.card import compute_card_data, render_card_svg
    from session_loom.models import Session, TokenUsage, Turn
    from session_loom.parsers.common import finalize_session
    from session_loom.pricing import estimate_cache_savings_usd
    from session_loom.top import build_top_snapshot, render_top_dashboard

    # Exact pricing math: Claude Opus input=$15/M, cache_read=$1.5/M -> 1M cache reads saves $13.50
    opus_usage = TokenUsage(input_tokens=100_000, output_tokens=10_000, cache_read_tokens=1_000_000)
    assert estimate_cache_savings_usd("claude-opus-4-6", opus_usage) == 13.5
    assert estimate_cache_savings_usd("claude-opus-4-6", TokenUsage(input_tokens=50_000)) == 0.0

    # Sonnet: input=$3/M, cache_read=$0.3/M -> 500k cache reads saves $1.35
    sonnet_usage = TokenUsage(input_tokens=50_000, output_tokens=5_000, cache_read_tokens=500_000)
    assert estimate_cache_savings_usd("claude-sonnet-4-5", sonnet_usage) == 1.35

    with SessionStore(tmp_path / "savings.db") as store:
        s1 = finalize_session(
            Session(
                id="claude:opus-1",
                agent="claude",
                source_path="/tmp/o1.jsonl",
                project="core-api",
                model="claude-opus-4-6",
                updated_at="2026-12-16T10:00:00Z",
                turns=[Turn(index=0, role="assistant", text="done", model="claude-opus-4-6", usage=opus_usage)],
            )
        )
        s2 = finalize_session(
            Session(
                id="codex:gpt5-1",
                agent="codex",
                source_path="/tmp/g1.jsonl",
                project="core-api",
                model="gpt-5-codex",
                updated_at="2026-12-16T11:00:00Z",
                turns=[
                    Turn(
                        index=0,
                        role="assistant",
                        text="done",
                        model="gpt-5-codex",
                        usage=TokenUsage(input_tokens=40_000, output_tokens=4_000, cache_read_tokens=200_000),
                    )
                ],
            )
        )
        store.upsert_session(s1)
        store.upsert_session(s2)
        store._conn.commit()

        stats = compute_analytics(store)
        # Opus saved $13.50; gpt-5-codex matches "gpt-5" ($1.25 - $0.125 = $1.125/M * 0.2M = $0.225)
        assert stats["cache_savings_usd"] == 13.725
        assert stats["active_days"] == 1
        assert stats["longest_streak_days"] == 1
        assert len(stats["heatmap_days"]) == 1
        by_model = {m["model"]: m for m in stats["by_model"]}
        assert by_model["claude-opus-4-6"]["cache_savings_usd"] == 13.5
        assert by_model["gpt-5-codex"]["cache_savings_usd"] == 0.225

        # Top dashboard includes Cache Saved & By Model
        snap = build_top_snapshot(store)
        rendered = render_top_dashboard(snap, color=False)
        assert "Cache Saved:" in rendered
        assert "By Model" in rendered
        assert "claude-opus-4-6" in rendered
        assert "gpt-5-codex" in rendered

        # Shareable SVG card includes cache savings subtitle (Python banker's rounding: round(13.725, 2) == 13.72)
        card_data = compute_card_data(store)
        assert card_data["cache_savings_usd"] == 13.72
        svg = render_card_svg(card_data, theme="dark")
        assert "saved ~$13.72 vs uncached" in svg

        # Auto-redacted RFC 4180 CSV ledger export
        import csv as _csv
        import io as _io

        from session_loom.analytics import export_sessions_csv

        csv_text = export_sessions_csv(store)
        rows = list(_csv.DictReader(_io.StringIO(csv_text)))
        assert len(rows) == 2
        by_id = {r["session_id"]: r for r in rows}
        assert float(by_id["claude:opus-1"]["cache_savings_usd"]) == 13.5
        assert float(by_id["codex:gpt5-1"]["cache_savings_usd"]) == 0.225


def test_cross_agent_shell_commands_dedup_redaction_and_mcp(tmp_path: Path) -> None:
    from session_loom.commands import extract_commands, format_commands_markdown
    from session_loom.mcp_server import McpServer
    from session_loom.models import Session, ToolCall, Turn
    from session_loom.parsers.common import finalize_session

    with SessionStore(tmp_path / "cmds.db") as store:
        s1 = finalize_session(
            Session(
                id="claude:cmd-1",
                agent="claude",
                source_path="/tmp/c1.jsonl",
                project="api",
                updated_at="2026-12-16T10:00:00Z",
                turns=[
                    Turn(
                        index=0,
                        role="assistant",
                        timestamp="2026-12-16T10:00:10Z",
                        text="Running tests",
                        tool_calls=[
                            ToolCall(
                                name="Bash",
                                kind="shell",
                                command="pytest  tests/test_auth.py -q",
                                output_preview="FAILED test_token",
                                is_error=True,
                            ),
                            ToolCall(
                                name="Bash",
                                kind="shell",
                                command="curl -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.SuperSecretToken987654321' https://api.example.com/health",
                                output_preview="200 OK",
                                is_error=False,
                            ),
                        ],
                    )
                ],
            )
        )
        s2 = finalize_session(
            Session(
                id="codex:cmd-2",
                agent="codex",
                source_path="/tmp/c2.jsonl",
                project="api",
                updated_at="2026-12-16T11:00:00Z",
                turns=[
                    Turn(
                        index=0,
                        role="assistant",
                        timestamp="2026-12-16T11:00:10Z",
                        text="Re-running tests after fix",
                        tool_calls=[
                            ToolCall(
                                name="exec_command",
                                kind="shell",
                                command="pytest tests/test_auth.py -q",
                                output_preview="12 passed",
                                is_error=False,
                            )
                        ],
                    )
                ],
            )
        )
        store.upsert_session(s1)
        store.upsert_session(s2)
        store._conn.commit()

        rep = extract_commands(store)
        assert rep["total_executions"] == 3
        assert rep["unique_commands"] == 2
        assert rep["failed_executions"] == 1
        # Most frequently executed command comes first and merges whitespace variants across agents
        top = rep["commands"][0]
        assert top["command"] == "pytest tests/test_auth.py -q"
        assert top["runs"] == 2
        assert top["ok_runs"] == 1
        assert top["error_runs"] == 1
        assert top["agents"] == ["claude", "codex"]
        assert "FAILED test_token" in top["last_error_preview"]

        # Secret inside curl command MUST be redacted
        curl_row = [c for c in rep["commands"] if "curl" in c["command"]][0]
        assert "SuperSecretToken987654321" not in curl_row["command"]
        assert "[REDACTED:BEARER_TOKEN]" in curl_row["command"]

        # Failed-only filter
        failed_rep = extract_commands(store, status="failed")
        assert len(failed_rep["commands"]) == 1
        assert failed_rep["commands"][0]["command"] == "pytest tests/test_auth.py -q"

        # Markdown formatting
        md = format_commands_markdown(rep)
        assert "# Cross-Agent Shell Command History" in md
        assert "SuperSecretToken987654321" not in md

        # 16th MCP tool search_agent_commands
        srv = McpServer(store, auto_sync=False)
        tools_resp = srv.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert tools_resp is not None
        tool_names = [t["name"] for t in tools_resp["result"]["tools"]]
        assert "search_agent_commands" in tool_names

        call_resp = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "search_agent_commands", "arguments": {"query": "pytest", "status": "failed"}},
            }
        )
        assert call_resp is not None
        payload = json.loads(call_resp["result"]["content"][0]["text"])
        assert payload["unique_commands"] == 1
        assert payload["commands"][0]["runs"] == 2


def test_tool_and_mcp_reliability_telemetry(tmp_path: Path) -> None:
    from session_loom.mcp_server import McpServer
    from session_loom.models import Session, ToolCall, Turn
    from session_loom.parsers.common import finalize_session
    from session_loom.tools_telemetry import (
        compute_tool_telemetry,
        extract_mcp_server,
        format_tool_telemetry_text,
    )

    assert extract_mcp_server("mcp__playwright__browser_click") == "playwright"
    assert extract_mcp_server("mcp_github_create_pr") == "github"
    assert extract_mcp_server("Bash") is None

    with SessionStore(tmp_path / "tools.db") as store:
        s1 = finalize_session(
            Session(
                id="claude:t1",
                agent="claude",
                source_path="/tmp/t1.jsonl",
                project="web-app",
                updated_at="2026-12-17T08:00:00Z",
                turns=[
                    Turn(
                        index=0,
                        role="assistant",
                        text="Inspecting page",
                        tool_calls=[
                            ToolCall(
                                name="mcp__playwright__browser_click",
                                kind="web",
                                is_error=True,
                                output_preview="Timeout waiting for selector #submit",
                            ),
                            ToolCall(
                                name="mcp__playwright__browser_snapshot",
                                kind="web",
                                is_error=False,
                            ),
                            ToolCall(name="Bash", kind="shell", command="pytest", is_error=False),
                        ],
                    )
                ],
            )
        )
        store.upsert_session(s1)
        store._conn.commit()

        rep = compute_tool_telemetry(store)
        assert rep["total_calls"] == 3
        assert rep["total_errors"] == 1
        assert rep["unique_tools"] == 3
        assert rep["by_mcp_server"][0]["server"] == "playwright"
        assert rep["by_mcp_server"][0]["calls"] == 2
        assert rep["by_mcp_server"][0]["errors"] == 1
        assert rep["by_mcp_server"][0]["tool_count"] == 2

        failed_only = compute_tool_telemetry(store, failed_only=True)
        assert len(failed_only["tools"]) == 1
        assert failed_only["tools"][0]["name"] == "mcp__playwright__browser_click"
        assert failed_only["tools"][0]["last_error_session_id"] == "claude:t1"

        txt = format_tool_telemetry_text(rep)
        assert "By MCP Server:" in txt
        assert "playwright" in txt

        # 17th MCP tool: get_tool_telemetry
        srv = McpServer(store, auto_sync=False)
        res = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/call",
                "params": {"name": "get_tool_telemetry", "arguments": {"failed_only": True}},
            }
        )
        assert res is not None
        mcp_data = json.loads(res["result"]["content"][0]["text"])
        assert mcp_data["tools"][0]["mcp_server"] == "playwright"


def test_regex_and_role_filtered_search_and_mcp(tmp_path: Path) -> None:
    import pytest

    from session_loom.mcp_server import McpServer
    from session_loom.models import Session, Turn
    from session_loom.parsers.common import finalize_session

    with SessionStore(tmp_path / "rx.db") as store:
        s1 = finalize_session(
            Session(
                id="claude:rx-1",
                agent="claude",
                source_path="/tmp/rx.jsonl",
                project="edge-proxy",
                updated_at="2026-12-17T10:00:00Z",
                turns=[
                    Turn(index=0, role="user", text="Investigate intermittent HTTP 502 and 504 gateway errors."),
                    Turn(index=1, role="assistant", text="Fixed upstream keepalive timeout causing HTTP 502 retries."),
                ],
            )
        )
        store.upsert_session(s1)
        store._conn.commit()

        # Regex search matches pattern and wraps matched text in [[...]]
        hits = store.search(r"HTTP\s+50[24]", regex=True)
        assert len(hits) == 2
        assert "[[HTTP 502]]" in hits[0].snippet

        # Role filter restricts to assistant only (works for both FTS and regex)
        asst_rx = store.search(r"HTTP\s+50[24]", regex=True, role="assistant")
        assert len(asst_rx) == 1
        assert asst_rx[0].role == "assistant"
        assert asst_rx[0].turn_index == 1

        user_fts = store.search("gateway", role="user")
        assert len(user_fts) == 1
        assert user_fts[0].role == "user"
        assert store.search("gateway", role="assistant") == []

        # Malformed regex raises clean ValueError
        with pytest.raises(ValueError, match="Invalid regular expression"):
            store.search("[unclosed", regex=True)

        # MCP search_sessions supports regex + role
        srv = McpServer(store, auto_sync=False)
        resp = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {
                    "name": "search_sessions",
                    "arguments": {"query": r"HTTP\s+502", "regex": True, "role": "assistant"},
                },
            }
        )
        assert resp is not None
        assert resp["result"]["isError"] is False
        mcp_hits = json.loads(resp["result"]["content"][0]["text"])["hits"]
        assert len(mcp_hits) == 1
        assert mcp_hits[0]["session_id"] == "claude:rx-1"
        assert mcp_hits[0]["turn_index"] == 1
        assert mcp_hits[0]["role"] == "assistant"


def test_init_onboarding_dry_run_apply_and_idempotency(tmp_path: Path) -> None:
    from session_loom.onboarding import format_init_text, run_init

    fake_home = tmp_path / "home"
    claude_proj = fake_home / ".claude" / "projects" / "-tmp-demo"
    claude_proj.mkdir(parents=True)
    # Create a minimal synthetic Claude Code JSONL transcript
    sample_jsonl = claude_proj / "abc12345.jsonl"
    sample_jsonl.write_text(
        json.dumps(
            {
                "type": "user",
                "timestamp": "2026-12-17T10:00:00Z",
                "cwd": "/tmp/demo",
                "message": {"role": "user", "content": "Add health check endpoint"},
            }
        )
        + "\n"
        + json.dumps(
            {
                "type": "assistant",
                "timestamp": "2026-12-17T10:00:10Z",
                "message": {
                    "role": "assistant",
                    "model": "claude-sonnet-4-5",
                    "content": [{"type": "text", "text": "Added /health endpoint and tests."}],
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    settings_path = fake_home / ".claude" / "settings.json"
    settings_path.write_text(json.dumps({"theme": "dark"}), encoding="utf-8")
    vault_dir = tmp_path / "vault"

    with SessionStore(tmp_path / "init.db") as store:
        # 1. Dry-run MUST NOT mutate settings.json, vault, or ~/.claude.json
        dry = run_init(
            store,
            apply=False,
            home=fake_home,
            vault_dir=vault_dir,
            command_override=("session-loom", ["mcp"]),
        )
        assert dry["apply"] is False
        assert "claude" in dry["detected_agents"]
        assert dry["sync"]["status"] == "would_sync"
        assert dry["guard"]["status"] == "would_protect"
        assert dry["archive"]["status"] == "would_archive"
        assert dry["mcp"]["status"] == "would_configure"
        assert "cleanupPeriodDays" not in json.loads(settings_path.read_text(encoding="utf-8"))
        assert not vault_dir.exists()
        assert not (fake_home / ".claude.json").exists()
        dry_txt = format_init_text(dry)
        assert "DRY-RUN" in dry_txt
        assert "session-loom init --apply" in dry_txt

        # 2. --apply executes sync, retention shield (preserving existing keys), vault archive & MCP registration
        applied = run_init(
            store,
            apply=True,
            home=fake_home,
            vault_dir=vault_dir,
            command_override=("session-loom", ["mcp"]),
        )
        assert applied["sync"]["status"] == "synced"
        assert applied["sync"]["total_sessions"] == 1
        assert applied["guard"]["status"] == "protected"
        cfg = json.loads(settings_path.read_text(encoding="utf-8"))
        assert cfg["theme"] == "dark"
        assert cfg["cleanupPeriodDays"] == 3650
        assert applied["archive"]["status"] == "archived"
        assert applied["archive"]["archived_new"] == 1
        assert applied["mcp"]["status"] == "configured"
        assert (fake_home / ".claude.json").is_file()
        assert "APPLIED" in format_init_text(applied)

        # 3. Re-running --apply is 100% idempotent
        second = run_init(
            store,
            apply=True,
            home=fake_home,
            vault_dir=vault_dir,
            command_override=("session-loom", ["mcp"]),
        )
        assert second["guard"]["status"] == "already_protected"
        assert second["archive"]["archived_new"] == 0
        assert second["archive"]["unchanged"] == 1
        assert second["mcp"]["status"] == "already_configured"


def test_project_portfolio_mcp_and_doctor_vacuum(tmp_path: Path) -> None:
    from session_loom.doctor import format_doctor_text, run_doctor
    from session_loom.mcp_server import McpServer
    from session_loom.projects import format_projects_text, list_project_portfolio

    with SessionStore(tmp_path / "portfolio.db") as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        items = list_project_portfolio(store, sort_by="cost")
        assert len(items) >= 4
        # payment-api has 2 sessions (claude + codex) and highest spend
        assert items[0]["project"] == "payment-api"
        assert items[0]["sessions"] == 2
        assert items[0]["agents"] == ["claude", "codex"]
        assert items[0]["cache_savings_usd"] > 0
        assert items[0]["files_edited_count"] >= 2

        by_err = list_project_portfolio(store, sort_by="errors")
        assert by_err[0]["errors"] >= 1

        tbl = format_projects_text(items)
        assert "payment-api" in tbl
        assert "Saved" in tbl

        # 18th MCP tool: list_projects
        srv = McpServer(store, auto_sync=False)
        resp = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 18,
                "method": "tools/call",
                "params": {"name": "list_projects", "arguments": {"sort_by": "sessions"}},
            }
        )
        assert resp is not None and not resp["result"]["isError"]
        mcp_projs = json.loads(resp["result"]["content"][0]["text"])["projects"]
        assert mcp_projs[0]["project"] == "payment-api"

        # doctor --vacuum compacts cleanly and returns before/after byte metrics
        doc = run_doctor(store, home=tmp_path / "empty-home", vault_dir=tmp_path / "v", vacuum=True)
        assert isinstance(doc["compaction"], dict)
        assert doc["compaction"]["after_bytes"] > 0
        assert "Compacted:" in format_doctor_text(doc)


def test_html_gallery_bulk_export_and_demo_projects_card(tmp_path: Path) -> None:
    from session_loom.exporter import export_collection

    with SessionStore(tmp_path / "gallery.db") as store:
        samples = build_sample_sessions()
        samples[0].title = "Incident </script><script>alert(1)</script> sk-ant-api03-secretvalue1234567890"
        for s in samples:
            store.upsert_session(s)
        store.set_annotation(samples[0].id, pinned=True, tags=["incident", "redis"], note="pinned")
        store._conn.commit()

        out_dir = tmp_path / "replay-gallery"
        rep = export_collection(store, out_dir, fmt="html", redact=True)
        assert rep["exported_sessions"] == len(samples)
        assert rep["projects"] >= 4
        assert "gallery_path" in rep
        gallery_file = Path(rep["gallery_path"])
        assert gallery_file.is_file()
        assert (out_dir / "INDEX.md").is_file()

        html_text = gallery_file.read_text(encoding="utf-8")
        assert "Session Loom Archive Gallery" in html_text
        assert "</script><script>alert(1)</script>" not in html_text
        assert "sk-ant-api03-secretvalue1234567890" not in html_text
        # Every linked .html replay must exist on disk
        html_files = [p for p in out_dir.rglob("*.html") if p.name != "index.html"]
        assert len(html_files) == len(samples)

    demo_out = generate_demo_html(tmp_path / "demo" / "index.html")
    demo_html = demo_out.read_text(encoding="utf-8")
    assert 'id="projects-card"' in demo_html
    assert '"projects":' in demo_html


def test_terminal_session_viewer_filters_colors_and_redaction() -> None:
    import pytest

    from session_loom.viewer import format_session_terminal, parse_turn_range

    assert parse_turn_range("3") == (2, 3)
    assert parse_turn_range("2-8") == (1, 8)
    assert parse_turn_range("5-") == (4, None)
    assert parse_turn_range("-10") == (0, 10)
    with pytest.raises(ValueError):
        parse_turn_range("0")
    with pytest.raises(ValueError):
        parse_turn_range("5-2")

    samples = build_sample_sessions()
    s = next(x for x in samples if x.id.startswith("claude:a91f4c20"))
    s.turns[0].text += " leaked=sk-ant-api03-SuperSecretToken1234567890"

    plain = format_session_terminal(s, color=False, redact=True)
    assert "Cache:" in plain and "Saved:" in plain and "Edited:" in plain
    assert "sk-ant-api03-SuperSecretToken1234567890" not in plain
    assert "\x1b[" not in plain

    colored = format_session_terminal(s, color=True, turns_spec="2-2", errors_only=True)
    assert "\x1b[" in colored
    assert "[ERR]" in colored
    assert "#1 [USER]" not in colored

    role_only = format_session_terminal(s, role="user", color=False)
    assert "#1 [USER]" in role_only
    assert "[ASSISTANT]" not in role_only


def test_whatif_model_cost_simulator_and_mcp_tool(tmp_path: Path) -> None:
    from session_loom.mcp_server import McpServer
    from session_loom.whatif import format_whatif_text, simulate_model_costs

    with SessionStore(tmp_path / "whatif.db") as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()

        rep = simulate_model_costs(store)
        assert rep["session_count"] == 6
        assert rep["actual_cost_usd"] > 0
        assert len(rep["scenarios"]) == 9
        # Sorted cheapest -> most expensive
        costs = [sc["simulated_cost_usd"] for sc in rep["scenarios"]]
        assert costs == sorted(costs)
        assert rep["scenarios"][0]["delta_usd"] < 0
        assert rep["scenarios"][-1]["model"] == "claude-opus-4"
        assert rep["scenarios"][-1]["delta_usd"] > 0

        tbl = format_whatif_text(rep)
        assert "What-If Model Cost Simulator" in tbl
        assert "Claude Opus 4" in tbl
        assert "DeepSeek" in tbl

        # 19th MCP tool: simulate_model_costs
        srv = McpServer(store, auto_sync=False)
        resp = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 19,
                "method": "tools/call",
                "params": {
                    "name": "simulate_model_costs",
                    "arguments": {"models": ["claude-opus-4", "claude-sonnet-4", "gpt-5-mini"]},
                },
            }
        )
        assert resp is not None and not resp["result"]["isError"]
        mcp_rep = json.loads(resp["result"]["content"][0]["text"])
        assert len(mcp_rep["scenarios"]) == 3
        assert mcp_rep["scenarios"][0]["model"] == "gpt-5-mini"


def test_executive_telemetry_report_html_markdown_redaction_and_mcp(tmp_path: Path) -> None:
    from session_loom.mcp_server import McpServer
    from session_loom.report import build_report_data, render_report_html, render_report_markdown

    with SessionStore(tmp_path / "report.db") as store:
        samples = build_sample_sessions()
        samples[0].title = "Leaked sk-ant-api03-SuperSecretKey1234567890 </script><script>alert(1)</script>"
        for s in samples:
            store.upsert_session(s)
        store._conn.commit()

        data = build_report_data(store)
        assert data["stats"]["total_sessions"] == 6
        assert len(data["projects"]) >= 4
        assert len(data["whatif"]["scenarios"]) == 9

        md = render_report_markdown(data)
        assert "# AI Coding Telemetry Report" in md
        assert "## Project Portfolio" in md
        assert "## What-If Model Cost Simulator" in md
        assert "sk-ant-api03-SuperSecretKey1234567890" not in md

        html_doc = render_report_html(data)
        assert "AI Coding Telemetry Report" in html_doc
        assert "@media print" in html_doc
        assert "</script><script>alert(1)</script>" not in html_doc
        assert "sk-ant-api03-SuperSecretKey1234567890" not in html_doc

        # 20th MCP tool: generate_telemetry_report
        srv = McpServer(store, auto_sync=False)
        resp = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 20,
                "method": "tools/call",
                "params": {"name": "generate_telemetry_report", "arguments": {"format": "markdown"}},
            }
        )
        assert resp is not None and not resp["result"]["isError"]
        assert "# AI Coding Telemetry Report" in resp["result"]["content"][0]["text"]


def test_git_log_style_timeline_grouping_stat_oneline_and_redaction(tmp_path: Path) -> None:
    from session_loom.timeline import build_timeline, format_timeline_text

    with SessionStore(tmp_path / "tl.db") as store:
        samples = build_sample_sessions()
        samples[0].title = "Fix lock with sk-ant-api03-SuperSecretToken1234567890"
        for s in samples:
            store.upsert_session(s)
        store.set_annotation(samples[0].id, pinned=True, tags=["incident"], note="Root cause found")
        store._conn.commit()

        tl = build_timeline(store)
        assert tl["total_sessions"] == 6
        assert tl["total_days"] == 3
        assert tl["days"][0]["day"] == "2026-12-09"

        txt = format_timeline_text(tl, stat=True, color=False)
        assert "=== 2026-12-09" in txt
        assert "sk-ant-api03-SuperSecretToken1234567890" not in txt
        assert "#incident" in txt
        assert "note: Root cause found" in txt
        assert "+ " in txt

        one = format_timeline_text(tl, oneline=True, color=False)
        assert len(one.splitlines()) == 6

        pinned_tl = build_timeline(store, pinned_only=True, tag="incident")
        assert pinned_tl["total_sessions"] == 1





