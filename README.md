# session-loom

**Weave every AI coding agent's local sessions into one search engine, visual replay timeline, cross-agent handoff generator, and MCP memory server.**

[![CI](https://github.com/lostxiaoq/session-loom/actions/workflows/ci.yml/badge.svg)](https://github.com/lostxiaoq/session-loom/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live_Demo-Try_in_Browser-3b82f6?style=flat)](https://lostxiaoq.github.io/session-loom/)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0_stdlib_only-6366f1.svg)](#architecture)

> **[Try the Interactive Live Demo →](https://lostxiaoq.github.io/session-loom/)** *(runs 100% in your browser with sample multi-agent sessions — zero installation)*

![session-loom interactive workbench](docs/screenshot-workbench.png)

<details>
<summary>View Cross-Agent Workspace Analytics screenshot</summary>

![session-loom analytics](docs/screenshot-analytics.png)

</details>

---

## Why `session-loom`?

If you switch between **Claude Code**, **Codex CLI**, **Cursor**, **Antigravity**, **Gemini CLI**, **Cline / Roo Code**, **OpenCode**, **Aider**, **Pi**, and **Hermes**, your engineering memory is scattered across ten incompatible folders and log schemas:

- **Context amnesia on handoff**: Hit a rate limit in Claude Code and switch to Codex? The next agent has no idea which files were edited, which commands failed, or what was decided.
- **Fragmented history**: *"Where did we fix that Redis clock-skew bug last week?"* — nobody remembers which CLI they used.
- **Hidden token waste**: Retry loops, file thrashing, and broken prompt caches burn budget silently without visibility.
- **No safe way to share traces**: Raw transcripts leak API keys, Bearer tokens, and local home paths.

`session-loom` fixes all four **locally, offline, with zero runtime dependencies** (pure Python 3.10+ stdlib + SQLite FTS5).

---

## Supported Coding Agents (10 Auto-Discovered)

| Agent | Default Local Path | Tokens & Cache | Tools & Errors | Thinking |
| :--- | :--- | :---: | :---: | :---: |
| **Claude Code** | `~/.claude/projects/*/*.jsonl` | Yes | Yes | Yes |
| **OpenAI Codex CLI** | `~/.codex/sessions/**/*.jsonl` | Yes | Yes | Yes |
| **Cursor** | `Cursor/User/{global,workspace}Storage/**/state.vscdb` *(read-only)* | — | — | — |
| **Antigravity** | `~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl` | Yes | Yes | Yes |
| **Gemini CLI** | `~/.gemini/tmp/**/chats/session-*.{jsonl,json}` | Yes | Yes | Yes |
| **Cline / Roo Code** | `Code/User/globalStorage/saoudrizwan.claude-dev/tasks/*/api_conversation_history.json` | — | Yes | — |
| **OpenCode** | `~/.local/share/opencode/storage/session/**/*.json` | Yes | Yes | — |
| **Aider** | `.aider.chat.history.md` | — | — | — |
| **Pi Coding Agent** | `~/.pi/**/sessions/**/*.jsonl` | Yes | Yes | Yes |
| **Hermes Agent** | `~/.hermes/state.db` *(read-only SQLite)* | Yes | Yes | Yes |

---

## Quick Start (Zero Config)

Run directly with [`uvx`](https://docs.astral.sh/uv/) (no clone required):

```bash
# Launch the local interactive Web UI (http://127.0.0.1:4318)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom ui

# Full-text search across ALL agents (English FTS5 + CJK Chinese/Japanese/Korean)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom search "redis lock"

# Generate a redacted, token-budgeted handoff brief for the latest session
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom handoff --latest --budget 1800

# Export a self-contained, auto-redacted HTML replay to share with teammates
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom export <session-id> -o replay.html

# Diagnose retry loops, file thrashing, error bursts & cache waste (Grade A-D)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom diagnose <session-id>

# Cross-agent token, cache-hit, project hotspot & estimated API cost analytics
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom stats
```

Or install locally:

```bash
uv tool install git+https://github.com/lostxiaoq/session-loom.git
# Short alias `sloom` is installed alongside `session-loom`
sloom ui
```

---

## Zero-Config MCP Server (Let Any Agent Recall Any Other Agent)

Add `session-loom mcp` to Claude Code, Codex, Cursor, or Antigravity so your active agent can search and pull handoffs from **every other agent's past sessions**:

```json
{
  "mcpServers": {
    "session-loom": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/lostxiaoq/session-loom.git",
        "session-loom",
        "mcp"
      ]
    }
  }
}
```

Exposed MCP tools:
- `search_sessions(query, agent?, project?, limit?)` — FTS5 + CJK full-text search across all indexed agents
- `list_recent_sessions(agent?, project?, limit?)` — recent sessions with models, tokens, and costs
- `get_session_handoff(session_id, token_budget?)` — deterministic, auto-redacted handoff brief
- `get_session_trace(session_id, max_turns?)` — redacted turn-by-turn tool & response trace
- `get_usage_analytics(agent?)` — cross-agent token, cache hit ratio, and project breakdown
- `diagnose_session(session_id)` — detect retry loops, file thrashing, error bursts, context spikes & cache waste (grade A–D)

---

## Privacy & Automatic Secret Redaction

- **100% local**: Binds strictly to `127.0.0.1` and never phones home or sends transcripts to any LLM API.
- **Deterministic handoffs**: Goal, modified files, recent commands, failed tool outputs, and latest state are extracted deterministically — no API key needed.
- **Automatic redaction**: Every handoff, MCP response, and exported HTML replay automatically scrubs Anthropic/OpenAI/GitHub/AWS/Google/Slack/Stripe/HF/npm/PyPI keys, JWTs, `Bearer` headers, URL basic-auth passwords, `*_SECRET`/`*_TOKEN` env assignments, PEM private keys, and anonymizes your `$HOME` path to `~`.

---

## Interactive Web UI Shortcuts

| Key | Action |
| :---: | :--- |
| `/` | Focus global cross-agent search |
| `j` / `k` | Navigate sessions |
| `h` | Open Cross-Agent Handoff modal (Markdown / XML / JSON + token budget slider) |
| `e` | Download standalone redacted HTML replay |
| `t` | Toggle dark carbon / warm paper theme |
| `Esc` | Close modal / blur search |

---

## Architecture

- **Zero runtime dependencies** — uses Python 3.10+ stdlib (`sqlite3` with FTS5, `http.server`, `json`, `re`, `dataclasses`).
- **Incremental indexing** — fingerprints `(mtime, size)` per source file in `~/.cache/session-loom/index.db` (re-syncing hundreds of unchanged sessions takes `< 100ms`).
- **MIT Licensed** — contributions and new agent adapters are welcome!

```bash
git clone https://github.com/lostxiaoq/session-loom.git
cd session-loom
uv run --with pytest --with ruff pytest -v
uv run --with ruff ruff check src tests
```
