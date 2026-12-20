# session-loom

**`git blame` tells you *who* changed a line. `session-loom` tells you *why* — across all 16 of your AI coding agents, before your transcripts silently vanish after 30 days.**

[![CI](https://github.com/lostxiaoq/session-loom/actions/workflows/ci.yml/badge.svg)](https://github.com/lostxiaoq/session-loom/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live_Demo-Try_in_Browser-3b82f6?style=flat)](https://lostxiaoq.github.io/session-loom/)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0_stdlib_only-6366f1.svg)](#architecture)

> **[Try the Interactive Live Demo in Your Browser →](https://lostxiaoq.github.io/session-loom/)** *(zero install — try 1-click File Blame, `AGENTS.md` Distiller, CJK search, or **drop your own Claude/Codex/Gemini `.jsonl` directly into the browser — 100% client-side, 0 bytes uploaded**)*

![session-loom interactive workbench](docs/screenshot-workbench.png)

---

## Why Developers Need `session-loom`

1. **Claude Code silently deletes local transcripts after 30 days** (`cleanupPeriodDays` defaults to `30`). Git preserves your diffs, *not* the reasoning, rejected approaches, or debugging traces behind them.
   - `session-loom guard` audits your retention risk and `--fix` safely raises `cleanupPeriodDays` without touching other settings.
   - `session-loom archive` snapshots every session across all 16 agents into a permanent, deduplicated local vault (`~/.local/share/session-loom/vault/`).
2. **The Multi-Agent Context-Switch Tax**: Hit a rate limit in Claude Code and switch to Codex or Cursor?
   - `session-loom handoff --latest` deterministically extracts goal, modified files, commands, failed outputs, and latest state into an auto-redacted brief (Markdown / XML / JSON) — **zero LLM API calls**.
3. **"Why did this file change?" across every agent**:
   - `session-loom blame src/locks/redis_lock.py` lists every session across Claude Code, Codex, Cursor, Antigravity, Gemini CLI, etc. that edited or read that file, with the original prompt and outcome.

![session-loom cross-agent file blame](docs/screenshot-blame.png)

4. **Turn past sessions into reusable `AGENTS.md` / `CLAUDE.md` memory**:
   - `session-loom distill --project payment-api` extracts hotspot files, verified build/test commands, recurring failed commands/pitfalls, and an engineering log across all agents — ready to drop into `AGENTS.md`.
5. **Track model spend, prompt-cache savings, and hidden token waste**:
   - `session-loom top --since 7d --budget 25` and `session-loom stats` break down spend by agent and model, quantify exact dollars saved via prompt caching, and enforce budget guardrails; `session-loom diagnose <id>` grades any session (`A`–`D`) and flags retry loops, file thrashing, error bursts, low prompt-cache hit ratios, and context spikes.
6. **Generate a shareable "AI Coding Footprint" SVG Card**:
   - `session-loom card -o ai-coding-card.svg` renders a crisp 1200×630 dark/light SVG card with your multi-agent breakdown, prompt-cache hit rate & dollar savings, 20-week activity heatmap, and top projects — ready for GitHub READMEs, X, or team retros (100% local, auto-redacted).

![session-loom shareable AI Coding Footprint SVG card](docs/sample-card.svg)

<details>
<summary>View Cross-Agent Workspace Analytics & 30-Day Purge Shield screenshot</summary>

![session-loom analytics](docs/screenshot-analytics.png)

</details>

---

## Quick Start (Zero Dependencies, 1 Command)

Run directly with [`uvx`](https://docs.astral.sh/uv/) (Python 3.10+ stdlib only — zero third-party packages):

```bash
# 0. One-command safe onboarding: preview first, then --apply (sync + 30d purge shield + vault + 20-tool MCP)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom init
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom init --apply

# 1. Or run retention guard & vault backup individually
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom guard
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom archive

# 2. Launch the local interactive Web UI (http://127.0.0.1:4318)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom ui

# 3. Ask "Why did this file change?" across all 16 coding agents
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom blame redis_lock.py

# 4. Distill a project's multi-agent history into AGENTS.md (zero LLM API cost)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom distill --project my-repo -o AGENTS.memory.md

# 5. Full-text (FTS5 + CJK), regex (-E / grep / rg), git-log style timeline (log --stat), or colorized replay (show --latest)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom search "redis lock"
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom grep -E "HTTP [45]\d\d" --role assistant --since 7d
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom log --since 7d --stat
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom show --latest --errors-only --turns 1-12

# 6. Generate a redacted, token-budgeted cross-agent handoff brief
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom handoff --latest --budget 1800

# 7. Terminal spend, budget guardrail, cache-hit & friction dashboard across all 16 agents (--watch / --budget)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom top --since 7d --budget 25
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom diagnose <session-id>
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom stats --waste
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom stats --csv --since 30d -o ai-spend.csv

# 8. Export a single session (.html/.md/.json), bulk Obsidian folder (INDEX.md), or offline HTML replay gallery (index.html)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom export <session-id> -o replay.html
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom export <session-id> -o notes.md
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom export <session-id> -o replay.json
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom export --all -o ./ai-sessions-vault/
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom export --all --format html -o ./replay-gallery/

# 9. Compare two sessions side by side (e.g. Claude Code vs Codex on the same feature)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom diff <left-id> <right-id>

# 10. Live-watch active coding agents with real-time friction alerts & optional vault auto-archive
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom watch --auto-archive

# 11. Run environment diagnostics across all 16 agent paths, index DB, vault & retention shield (add --vacuum to compact DB)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom doctor --vacuum

# 12. Generate a shareable 1200x630 'AI Coding Footprint' SVG card (dark or light theme)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom card -o ai-coding-card.svg

# 13. Generate a ready-to-paste GitHub PR 'AI Context & Why' summary from your current git diff
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom pr-notes --collapsible

# 14. Auto-configure session-loom MCP for Claude Code, Cursor, Codex, Gemini CLI & Antigravity
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom setup-mcp        # safe dry-run
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom setup-mcp --apply

# 15. Native resume or cross-agent teleport a session (e.g. Claude -> Codex, with optional --copy / --exec)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom resume <session-id> --into codex --copy

# 16. Daily standup or weekly engineering digest grouped by project (Markdown / Slack / JSON)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom digest --days 1 --format slack

# 17. Pin key sessions, add persistent tags & personal notes (preserved across future syncs)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom pin <session-id> --note "Root cause verified"
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom tag <session-id> +incident +redis
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom list --pinned --tag redis

# 18. Install a non-destructive post-commit Git hook to auto-archive sessions in the background
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom hook install

# 19. Extract & export your best reusable prompts across all 16 agents (auto-redacted, zero LLM cost)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom prompts -o prompts.md

# 20. Audit all 16 agents' local transcripts for plaintext API keys & leaked secrets (masked output only)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom audit

# 21. Search, deduplicate & audit shell commands executed across all 16 agents (--failed / --succeeded / -o)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom commands pytest
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom commands --failed --since 7d

# 22. Audit cross-agent tool & MCP server reliability (call volume, category mix & failure rates)
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom tools --since 30d
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom tools --failed

# 23. Inspect your multi-agent project portfolio, run What-If model cost simulations, or export an executive HTML report
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom projects --sort cost --since 30d
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom whatif --since 30d
uvx --from git+https://github.com/lostxiaoq/session-loom.git session-loom report --since 30d -o ai-report.html
```

Or install globally (also registers the short `sloom` alias — works with `uv`, `pipx`, or plain Python 3.10+):

```bash
# With uv
uv tool install git+https://github.com/lostxiaoq/session-loom.git
sloom ui

# Or 1-line installer (auto-detects uv / pipx / python3 venv)
curl -fsSL https://raw.githubusercontent.com/lostxiaoq/session-loom/main/install.sh | sh
```

---

## Supported Coding Agents (16 Auto-Discovered)

| Agent | Default Local Path | Tokens & Cache | Tools & Errors | Thinking |
| :--- | :--- | :---: | :---: | :---: |
| **Claude Code** | `~/.claude/projects/*/*.jsonl` | Yes | Yes | Yes |
| **OpenAI Codex CLI** | `~/.codex/sessions/**/*.jsonl` | Yes | Yes | Yes |
| **Cursor** | `Cursor/User/{global,workspace}Storage/**/state.vscdb` *(read-only)* | — | — | — |
| **GitHub Copilot (CLI & VS Code Chat)** | `~/.copilot/session-state/*.jsonl` + `Code/User/workspaceStorage/*/chatSessions/*.json` | — | Yes | — |
| **Antigravity** | `~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl` | Yes | Yes | Yes |
| **Gemini CLI** | `~/.gemini/tmp/**/chats/session-*.{jsonl,json}` | Yes | Yes | Yes |
| **Cline** | `Code/User/globalStorage/saoudrizwan.claude-dev/tasks/*/api_conversation_history.json` | — | Yes | — |
| **Roo Code** | `Code/User/globalStorage/rooveterinaryinc.roo-cline/tasks/*/api_conversation_history.json` | — | Yes | — |
| **Kilo Code** | `Code/User/globalStorage/kilocode.kilo-code/tasks/*/api_conversation_history.json` | — | Yes | — |
| **Continue.dev** | `~/.continue/sessions/*.json` | — | — | — |
| **OpenCode** | `~/.local/share/opencode/storage/session/**/*.json` | Yes | Yes | — |
| **Block Goose** | `~/.local/share/goose/sessions/sessions.db` *(read-only SQLite + legacy `.jsonl`)* | Yes | Yes | Yes |
| **Charmbracelet Crush** | `.crush/crush.db` + `~/.local/share/crush/crush.db` *(read-only SQLite)* | Yes | Yes | Yes |
| **Aider** | `.aider.chat.history.md` | — | — | — |
| **Pi Coding Agent** | `~/.pi/**/sessions/**/*.jsonl` | Yes | Yes | Yes |
| **Hermes Agent** | `~/.hermes/state.db` *(read-only SQLite)* | Yes | Yes | Yes |

---

## Zero-Config MCP Server (Let Any Agent Recall Any Other Agent)

Add `session-loom mcp` to Claude Code, Codex, Cursor, or Antigravity so your active agent can search, blame files, and pull handoffs from **every other agent's past sessions**:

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

Exposed MCP tools (20 total):
- `search_sessions(query, agent?, project?, since?, role?, regex?, limit?)` — FTS5, CJK substring, and regex search across all 16 indexed agents with optional turn-role filtering
- `list_recent_sessions(agent?, project?, sort_by?, since?, has_errors?, pinned_only?, tag?, limit?)` — sessions sorted by recency, cost, tokens, or errors, with pinned & tag filters
- `list_projects(sort_by?, agent?, since?, limit?)` — cross-agent project portfolio with spend, prompt-cache savings, cache hit rate, errors, top model & active agents per repo
- `simulate_model_costs(models?, agent?, project?, since?)` — What-If Model Cost Simulator: re-price your real token/cache distribution across frontier & fast models
- `generate_telemetry_report(agent?, project?, since?, format?)` — auto-redacted executive AI coding telemetry report (Markdown or JSON) combining KPIs, Project Portfolio, What-If simulation, Tool reliability & Friction hotspots
- `annotate_session(session_id, pinned?, add_tags?, remove_tags?, note?)` — pin/bookmark sessions, add/remove tags, and attach persistent personal notes
- `extract_top_prompts(agent?, project?, since?, category?, limit?)` — mine & rank high-signal reusable prompts across all 16 agents
- `audit_session_secrets(agent?, project?, since?, limit?)` — scan local transcripts for plaintext credentials (returns masked previews only)
- `search_agent_commands(query?, agent?, project?, since?, status?, limit?)` — search & deduplicate auto-redacted shell commands executed across all 16 agents (with run counts, success rates & latest error preview)
- `get_tool_telemetry(agent?, project?, since?, failed_only?, limit?)` — aggregate tool call volumes, category mix, auto-detected MCP server rollups & failure rates
- `get_waste_leaderboard(agent?, since?, limit?)` — top friction & token-burn hotspots across all agents
- `blame_file(file, limit?)` — answer *"Why did this file change?"* across all coding agents
- `generate_pr_notes(files?, branch?, project?, collapsible?)` — synthesize an auto-redacted GitHub PR "AI Context & Why" block
- `get_work_digest(days?, project?, format?)` — deterministic daily standup or weekly engineering digest grouped by project
- `distill_project_memory(project, max_sessions?)` — generate deterministic `AGENTS.md` project memory
- `compare_sessions(left_id, right_id)` — side-by-side comparison of tokens, cache hit, cost, efficiency & file overlap
- `get_session_handoff(session_id, token_budget?)` — deterministic, auto-redacted handoff brief
- `get_session_trace(session_id, max_turns?)` — redacted turn-by-turn tool & response trace
- `diagnose_session(session_id)` — detect retry loops, file thrashing, error bursts & cache waste
- `get_usage_analytics(agent?, since?)` — cross-agent token, cache hit ratio, and project breakdown

---

## Privacy & Automatic Secret Redaction

- **100% local & offline**: Binds strictly to `127.0.0.1`; never uploads transcripts or calls external LLM APIs.
- **Automatic redaction**: Every handoff, blame result, distilled `AGENTS.md`, MCP response, and exported HTML replay automatically scrubs 16 credential families (Anthropic, OpenAI, GitHub, AWS, Google, Slack, Stripe, HuggingFace, npm, PyPI, JWTs, `Bearer` headers, URL basic-auth passwords, `*_SECRET`/`*_TOKEN` env assignments, PEM private keys) and anonymizes `$HOME` to `~`.

---

## Interactive Web UI Shortcuts

| Key | Action |
| :---: | :--- |
| `⌘K` / `Ctrl+K` | Open Command Palette (fuzzy search actions, sessions, tags & exports) |
| `/` | Focus global cross-agent search |
| `j` / `k` | Navigate sessions |
| `h` | Open Cross-Agent Handoff modal (Markdown / XML / JSON + token budget slider) |
| `p` | Open GitHub PR "AI Context & Why" Notes modal (auto-redacted, optional `<details>`) |
| `r` | Copy native Resume or cross-agent Teleport command to clipboard |
| `c` | Open Cross-Agent Session Diff / Compare modal |
| `d` | Open `AGENTS.md` Project Memory Distiller |
| `e` | Download standalone redacted HTML replay |
| `s` | Pin / unpin the currently open session |
| `b` | Toggle `★ Pinned` sidebar filter |
| `f` | Toggle `Errors`-only sidebar filter |
| `t` | Toggle dark carbon / warm paper theme |
| `?` | Show interactive keyboard shortcuts cheat sheet |
| `Esc` | Close modal / blur search |

---

## Architecture & Development

- **Zero runtime dependencies** — Python 3.10+ stdlib (`sqlite3` with FTS5, `http.server`, `json`, `re`, `dataclasses`).
- **Incremental indexing** — fingerprints `(mtime, size)` per source file in `~/.cache/session-loom/index.db` (re-syncing hundreds of unchanged sessions takes `< 100ms`).
- **MIT Licensed** — PRs for additional agent adapters and improvements are very welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) to add a new coding agent adapter in ~40 lines.

```bash
git clone https://github.com/lostxiaoq/session-loom.git
cd session-loom
uv run --with pytest pytest -v -W error
uvx ruff check src tests
```
