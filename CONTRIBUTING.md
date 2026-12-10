# Contributing to `session-loom`

Thank you for contributing to `session-loom`! We keep the core **zero-dependency (Python 3.10+ stdlib only)** and **100% local/privacy-first**.

## Quick Development Setup

```bash
git clone https://github.com/lostxiaoq/session-loom.git
cd session-loom
uv run --with pytest pytest -v -W error
uvx ruff check src tests
```

## How to Add a New Coding Agent Adapter (40–60 Lines)

Every agent adapter converts local transcripts into our shared `Session` / `Turn` / `ToolCall` dataclasses (`src/session_loom/models.py`):

1. Add a parser function in `src/session_loom/parsers/extra.py` (or a dedicated module) that returns `Session | None` or `list[Session]`, finalized via `finalize_session(session, path)`.
2. Register the agent name in `SUPPORTED_AGENTS`, add its default root in `default_agent_roots()`, yield sources in `discover_sources()`, and dispatch in `parse_source()` inside `src/session_loom/parsers/__init__.py`.
3. Add a color token in `AGENT_COLORS` inside `src/session_loom/card.py` and `src/session_loom/ui_template.py`.
4. Add a **100% synthetic** fixture test in `tests/test_parsers.py` (never commit real user transcripts or private paths).
5. Run `pytest -v -W error` and `ruff check src tests` before opening a PR.

## Core Principles

- **Zero third-party runtime dependencies**: stdlib only (`sqlite3`, `http.server`, `json`, `re`, etc.).
- **Read-only on agent stores**: never mutate another tool's SQLite DB or JSONL logs (only `guard --fix` and `setup-mcp --apply` write config files, always with explicit opt-in and safe backups).
- **Redaction by default**: any output meant for sharing, handoffs, MCP, PR notes, or exports must pass through `redactor.py`.
