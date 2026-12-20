"""End-to-end CLI smoke & contract tests across all session-loom subcommands."""

from __future__ import annotations

import json
from pathlib import Path

from session_loom.cli import main
from session_loom.demo_data import build_sample_sessions
from session_loom.store import SessionStore


def _seed_db(db_path: Path) -> None:
    with SessionStore(db_path) as store:
        for s in build_sample_sessions():
            store.upsert_session(s)
        store._conn.commit()


def test_cli_end_to_end_all_major_subcommands(tmp_path: Path, capsys) -> None:
    db = tmp_path / "loom.db"
    _seed_db(db)
    base = ["--db", str(db), "--no-sync"]

    # list --json + --sort cost + --has-errors
    assert main([*base, "list", "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed) == 6

    assert main([*base, "list", "--sort", "cost", "--has-errors", "--json"]) == 0
    err_sorted = json.loads(capsys.readouterr().out)
    assert len(err_sorted) >= 1
    assert all(item["error_count"] > 0 for item in err_sorted)

    # search --json (English & CJK)
    assert main([*base, "search", "fencing-token", "--json"]) == 0
    hits = json.loads(capsys.readouterr().out)
    assert len(hits) >= 1

    assert main([*base, "search", "两阶段", "--json"]) == 0
    zh_hits = json.loads(capsys.readouterr().out)
    assert len(zh_hits) == 1

    # show
    assert main([*base, "show", "a91f4c20"]) == 0
    assert "Fix distributed Redis lock" in capsys.readouterr().out

    # handoff
    assert main([*base, "handoff", "a91f4c20", "--format", "markdown"]) == 0
    ho_out = capsys.readouterr().out
    assert "# Cross-Agent Handoff Brief" in ho_out
    assert "[REDACTED:ANTHROPIC_KEY]" in ho_out

    # blame
    assert main([*base, "blame", "redis_lock.py", "--json"]) == 0
    blame_out = json.loads(capsys.readouterr().out)
    assert blame_out["total_matches"] == 2

    # distill
    assert main([*base, "distill", "--project", "payment-api"]) == 0
    assert "Distilled Project Memory" in capsys.readouterr().out

    # diff
    assert main([*base, "diff", "a91f4c20", "019df41b"]) == 0
    assert "Cross-Agent Session Comparison" in capsys.readouterr().out

    # diagnose
    assert main([*base, "diagnose", "a91f4c20", "--json"]) == 0
    diag = json.loads(capsys.readouterr().out)
    assert diag["grade"] in ("A", "B", "C", "D")

    # export HTML, Markdown & JSON
    html_out = tmp_path / "replay.html"
    md_out = tmp_path / "replay.md"
    json_out = tmp_path / "replay.json"
    assert main([*base, "export", "a91f4c20", "-o", str(html_out)]) == 0
    assert main([*base, "export", "a91f4c20", "-o", str(md_out)]) == 0
    assert main([*base, "export", "a91f4c20", "-o", str(json_out)]) == 0
    capsys.readouterr()
    assert "session-loom replay" in html_out.read_text(encoding="utf-8")
    assert md_out.read_text(encoding="utf-8").startswith("---\n")
    exported_json = json.loads(json_out.read_text(encoding="utf-8"))
    assert exported_json["schema"] == "session-loom/v1"
    assert exported_json["secrets_redacted"] >= 1
    assert exported_json["session"]["id"].startswith("claude:a91f4c20")

    # card SVG
    svg_out = tmp_path / "card.svg"
    assert main([*base, "card", "-o", str(svg_out), "--theme", "light"]) == 0
    capsys.readouterr()
    assert svg_out.read_text(encoding="utf-8").startswith("<svg ")

    # pr-notes (alias: why)
    assert main([*base, "why", "-f", "src/locks/redis_lock.py", "--collapsible"]) == 0
    why_out = capsys.readouterr().out
    assert "<details>" in why_out
    assert "Why These Files Changed" in why_out

    # digest (alias: standup)
    assert main([*base, "standup", "--days", "7", "--format", "slack"]) == 0
    dig_out = capsys.readouterr().out
    assert "*Engineering Digest" in dig_out

    # resume (alias: teleport)
    assert main([*base, "teleport", "a91f4c20", "--into", "codex", "--json"]) == 0
    tele = json.loads(capsys.readouterr().out)
    assert tele["mode"] == "teleport"
    assert tele["target_agent"] == "codex"

    # stats --json
    assert main([*base, "stats", "--json"]) == 0
    stats = json.loads(capsys.readouterr().out)
    assert stats["total_sessions"] == 6

    # archive to custom vault
    vault = tmp_path / "vault"
    assert main([*base, "archive", "--vault", str(vault), "--json"]) == 0
    arch = json.loads(capsys.readouterr().out)
    assert arch["archived_new"] == 6

    # doctor --json
    assert main([*base, "doctor", "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert len(doc["agents"]) == 16

    # stats --since (also verifying --db / --no-sync work AFTER the subcommand!)
    assert main(["stats", "--since", "2026-12-09T00:00:00Z", "--json", "--db", str(db), "--no-sync"]) == 0
    recent_st = json.loads(capsys.readouterr().out)
    assert recent_st["total_sessions"] == 2

    # pin / tag / list --pinned --tag / unpin
    assert main([*base, "pin", "a91f4c20", "--note", "Golden Redis fix", "--json"]) == 0
    pin_out = json.loads(capsys.readouterr().out)
    assert pin_out["pinned"] is True
    assert pin_out["note"] == "Golden Redis fix"

    assert main([*base, "tag", "a91f4c20", "+incident", "+redis", "--json"]) == 0
    tag_out = json.loads(capsys.readouterr().out)
    assert tag_out["tags"] == ["incident", "redis"]

    assert main([*base, "tag", "--list", "--json"]) == 0
    all_tags = json.loads(capsys.readouterr().out)
    assert any(t["tag"] == "incident" and t["count"] == 1 for t in all_tags)

    assert main([*base, "list", "--pinned", "--tag", "redis", "--json"]) == 0
    pinned_listed = json.loads(capsys.readouterr().out)
    assert len(pinned_listed) == 1
    assert pinned_listed[0]["id"].startswith("claude:a91f4c20")

    assert main([*base, "unpin", "a91f4c20", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["pinned"] is False

    # export --all (Obsidian / knowledge-base bulk Markdown vault + INDEX.md MOC)
    bulk_dir = tmp_path / "obsidian-export"
    assert main([*base, "export", "--all", "-o", str(bulk_dir), "--json"]) == 0
    bulk_rep = json.loads(capsys.readouterr().out)
    assert bulk_rep["exported_sessions"] == 6
    assert bulk_rep["projects"] >= 4
    idx_txt = (bulk_dir / "INDEX.md").read_text(encoding="utf-8")
    assert "# AI Coding Sessions Index (6 sessions)" in idx_txt
    assert "payment-api" in idx_txt
    md_files = list(bulk_dir.glob("*/*.md"))
    assert len(md_files) == 6
    assert all("sk-ant-api03-DemoSecretKey" not in p.read_text(encoding="utf-8") for p in md_files)

    # top (dashboard text + budget guardrail + JSON + --since + --fail-over-budget)
    assert main([*base, "top", "--budget", "5.0", "--no-color"]) == 0
    top_txt = capsys.readouterr().out
    assert "session-loom top" in top_txt
    assert "By Coding Agent" in top_txt
    assert "Daily Token Trend" in top_txt
    assert "Friction & Spend Watchlist" in top_txt
    assert "ON TRACK" in top_txt

    assert main([*base, "top", "--budget", "0.05", "--fail-over-budget", "--json"]) == 2
    over_js = json.loads(capsys.readouterr().out)
    assert over_js["budget"]["status"] == "over"

    assert main(["top", "--since", "2026-12-09T00:00:00Z", "--json", "--db", str(db), "--no-sync"]) == 0
    top_js = json.loads(capsys.readouterr().out)
    assert top_js["stats"]["total_sessions"] == 2
    assert "waste" in top_js

    # hook (status / install / uninstall on temp git repo)
    import subprocess

    git_repo = tmp_path / "hook-repo"
    git_repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=git_repo, check=True)
    assert main([*base, "hook", "install", "--repo", str(git_repo), "--json"]) == 0
    hk_in = json.loads(capsys.readouterr().out)
    assert hk_in["results"][0]["status"] == "installed"
    assert main([*base, "hook", "status", "--repo", str(git_repo), "--json"]) == 0
    hk_st = json.loads(capsys.readouterr().out)
    assert hk_st["hooks"][0]["installed"] is True
    assert main([*base, "hook", "uninstall", "--repo", str(git_repo), "--json"]) == 0
    capsys.readouterr()

    # prompts (cross-agent prompt library)
    assert main([*base, "prompts", "--json"]) == 0
    pr_items = json.loads(capsys.readouterr().out)
    assert len(pr_items) >= 4
    pr_md_path = tmp_path / "prompts.md"
    assert main([*base, "prompts", "-o", str(pr_md_path)]) == 0
    capsys.readouterr()
    assert "# Cross-Agent Prompt Library" in pr_md_path.read_text(encoding="utf-8")

    # audit (secret leak scanner — masked output only + --fail-on-secrets exit code 2)
    assert main([*base, "audit", "--fail-on-secrets", "--json"]) == 2
    aud_raw = capsys.readouterr().out
    assert "sk-ant-api03-DemoSecretKey" not in aud_raw
    aud_js = json.loads(aud_raw)
    assert aud_js["total_findings"] >= 1
    assert aud_js["findings"][0]["kind"] == "ANTHROPIC_KEY"

    # commands (cross-agent shell command explorer + aliases)
    assert main([*base, "commands", "--json"]) == 0
    cmd_rep = json.loads(capsys.readouterr().out)
    assert cmd_rep["total_executions"] >= 2
    assert cmd_rep["unique_commands"] >= 1
    assert any("pytest" in c["command"] for c in cmd_rep["commands"])
    cmd_md_path = tmp_path / "commands.md"
    assert main([*base, "cmd", "--failed", "-o", str(cmd_md_path)]) == 0
    capsys.readouterr()
    assert "# Cross-Agent Shell Command History" in cmd_md_path.read_text(encoding="utf-8")

    # stats --csv (auto-redacted spend & token ledger)
    csv_path = tmp_path / "spend.csv"
    assert main([*base, "stats", "--csv", "-o", str(csv_path)]) == 0
    capsys.readouterr()
    csv_body = csv_path.read_text(encoding="utf-8")
    assert "session_id,updated_at,agent,model,project" in csv_body
    assert "cache_savings_usd" in csv_body
    assert "sk-ant-api03-DemoSecretKey" not in csv_body

    # search (FTS5 + regex -E + role filter + grep/rg alias + invalid regex handling)
    assert main([*base, "grep", "-E", r"time\.(monotonic|time)", "--role", "assistant", "--json"]) == 0
    rx_hits = json.loads(capsys.readouterr().out)
    assert len(rx_hits) >= 1
    assert all(h["role"] == "assistant" for h in rx_hits)
    assert all("sk-ant-api03-DemoSecretKey" not in h["snippet"] for h in rx_hits)
    assert main([*base, "search", "-E", "[bad-regex"]) == 1
    capsys.readouterr()

    # tools (cross-agent tool & MCP server reliability telemetry)
    assert main([*base, "tools", "--json"]) == 0
    tools_rep = json.loads(capsys.readouterr().out)
    assert tools_rep["total_calls"] >= 4
    assert len(tools_rep["by_kind"]) >= 2
    assert main([*base, "tools", "--failed"]) == 0
    tools_txt = capsys.readouterr().out
    assert "Tool Calls:" in tools_txt

    # projects (cross-agent project portfolio) + doctor --vacuum
    assert main([*base, "projects", "--sort", "cost", "--json"]) == 0
    proj_js = json.loads(capsys.readouterr().out)
    assert proj_js[0]["project"] == "payment-api"
    assert main([*base, "projects", "--sort", "sessions"]) == 0
    assert "payment-api" in capsys.readouterr().out
    assert main([*base, "doctor", "--vacuum", "--json"]) == 0
    doc_vac = json.loads(capsys.readouterr().out)
    assert isinstance(doc_vac["compaction"], dict)

    # show (--latest, --turns, --errors-only, and auto-redacted --json)
    assert main([*base, "show", "--latest", "--agent", "claude", "--errors-only", "--no-color"]) == 0
    show_err = capsys.readouterr().out
    assert "[ERR]" in show_err
    assert "Saved:" in show_err
    assert main([*base, "show", "--latest", "--agent", "claude", "--json"]) == 0
    show_js = json.loads(capsys.readouterr().out)
    assert show_js["agent"] == "claude"
    assert main([*base, "show", "--latest", "--turns", "bad-range"]) == 2
    capsys.readouterr()

    # whatif (alias: simulate)
    assert main([*base, "whatif", "--json"]) == 0
    wi_js = json.loads(capsys.readouterr().out)
    assert wi_js["session_count"] == 6
    assert len(wi_js["scenarios"]) == 9
    assert main([*base, "simulate", "--models", "claude-opus-4,gpt-5-mini"]) == 0
    wi_txt = capsys.readouterr().out
    assert "What-If Model Cost Simulator" in wi_txt
    assert "GPT-5 mini" in wi_txt

    # report (.html + markdown stdout)
    rep_html = tmp_path / "exec-report.html"
    assert main([*base, "report", "-o", str(rep_html)]) == 0
    capsys.readouterr()
    assert rep_html.is_file() and "AI Coding Telemetry Report" in rep_html.read_text(encoding="utf-8")
    assert main([*base, "report", "--format", "markdown"]) == 0
    assert "## What-If Model Cost Simulator" in capsys.readouterr().out

    # log (alias: timeline)
    assert main([*base, "log", "--stat", "--no-color"]) == 0
    log_out = capsys.readouterr().out
    assert "=== 2026-12-09" in log_out
    assert main([*base, "timeline", "--oneline", "--json"]) == 0
    tl_js = json.loads(capsys.readouterr().out)
    assert tl_js["total_sessions"] == 6

    # init (dry-run JSON check — safe, never mutates real home)
    assert main([*base, "init", "--json"]) == 0
    init_js = json.loads(capsys.readouterr().out)
    assert init_js["apply"] is False
    assert "guard" in init_js and "archive" in init_js and "mcp" in init_js

    # completion (bash, zsh, fish)
    for sh in ("bash", "zsh", "fish"):
        assert main([*base, "completion", sh]) == 0
        comp_out = capsys.readouterr().out
        assert "session-loom" in comp_out
        assert "init" in comp_out
        assert "pr-notes" in comp_out
        assert "pin" in comp_out
        assert "top" in comp_out
        assert "hook" in comp_out
        assert "prompts" in comp_out
        assert "commands" in comp_out
        assert "tools" in comp_out
        assert "audit" in comp_out
