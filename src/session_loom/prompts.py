"""Deterministic Cross-Agent Prompt Library extractor (`session-loom prompts`).

Mines high-signal, auto-redacted user prompts across all 16 AI coding agents so
developers can rediscover, categorize, and reuse their best debugging, TDD,
architecture, and performance prompts with zero LLM API calls.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .redactor import redact_str
from .store import SessionStore, _parse_since_cutoff

_TRIVIAL_RE = re.compile(
    r"^(?:ok|okay|yes|yep|yeah|no|nope|sure|thanks|thank you|thx|lgtm|done|continue|go ahead|"
    r"proceed|looks good|try again|fix it|run tests|ship it|good|nice|great|"
    r"好的|好|可以|继续|继续吧|行|嗯|收到|谢谢|停止|暂停)[.!?\s。！？]*$",
    re.IGNORECASE,
)

_BOILERPLATE_PREFIXES = (
    "<session_context>",
    "<recommended_context>",
    "<scheduled-task",
    "<command-name>",
    "# agents.md instructions",
    "background (from the session",
    "files mentioned by the user:",
)

_HARNESS_GENERATED_PREFIXES = (
    "this session is being continued from a previous conversation",
    "the following is a summary of the conversation history",
    "the following is a <system_message>",
    "<context_summary>",
    "<system_message>",
    "if this event is something the user would act on now",
    "you are resuming a previous conversation",
)

_BARE_PATH_RE = re.compile(r"^(?:~|/|https?://)[^\n]{5,}$")

_CATEGORY_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "security",
        re.compile(
            r"\b(auth|oauth|jwt|csrf|xss|ssrf|secret|token|redact|encrypt|permission|vuln|security|sandbox|cve)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "testing",
        re.compile(
            r"\b(test|tests|pytest|vitest|jest|playwright|tdd|regression|coverage|mock|fixture|e2e|unit test)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "performance",
        re.compile(
            r"\b(perf|performance|latency|benchmark|optimiz|fts5|index|cache|memory|leak|slow|profil|speed|throughput|性能|优化)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "bugfix",
        re.compile(
            r"\b(fix|bug|race|deadlock|crash|error|fail|broken|overflow|timeout|leak|skew|retry|flaky|修复|排查|报错)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "architecture",
        re.compile(
            r"\b(refactor|architect|design|migrate|schema|extract|split|interface|abstraction|module|api|重构|架构|设计)\b",
            re.IGNORECASE,
        ),
    ),
)


def classify_prompt(text: str) -> str:
    for cat, pat in _CATEGORY_RULES:
        if pat.search(text):
            return cat
    return "general"


def _clean_prompt_text(raw: str) -> str:
    text = redact_str((raw or "").strip(), anonymize_home=True)
    # Strip leading XML-like wrapper tags if present
    text = re.sub(r"^(?:<[a-zA-Z0-9_-]+(?:\s+[^>]*)?>[\s\S]*?</[a-zA-Z0-9_-]+>\s*)+", "", text).strip()
    low = text.lower()
    for pref in _BOILERPLATE_PREFIXES:
        if low.startswith(pref):
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            text = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
            low = text.lower()
    return text.strip()


def extract_prompts(
    store: SessionStore,
    *,
    agent: str | None = None,
    project: str | None = None,
    since: str | None = None,
    category: str | None = None,
    min_chars: int = 28,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Extract and rank high-signal user prompts across indexed sessions."""
    clauses = ["t.role = 'user'", "LENGTH(TRIM(t.text)) >= ?"]
    params: list[Any] = [max(10, min_chars)]
    if agent:
        clauses.append("s.agent = ?")
        params.append(agent)
    if project:
        clauses.append("LOWER(s.project) LIKE ?")
        params.append(f"%{project.lower()}%")
    cutoff = _parse_since_cutoff(since)
    if cutoff:
        clauses.append("s.updated_at >= ?")
        params.append(cutoff)

    sql = f"""
        SELECT
            s.id AS session_id,
            s.agent,
            s.project,
            s.title,
            s.updated_at,
            s.error_count,
            s.files_edited_json,
            COALESCE(a.pinned, 0) AS pinned,
            t.turn_index,
            t.text
        FROM turns t
        JOIN sessions s ON s.id = t.session_id
        LEFT JOIN session_annotations a ON a.session_id = s.id
        WHERE {' AND '.join(clauses)}
        ORDER BY COALESCE(a.pinned, 0) DESC, s.updated_at DESC, t.turn_index ASC
        LIMIT 800
    """
    rows = store._conn.execute(sql, params).fetchall()

    dedup: dict[str, dict[str, Any]] = {}
    for r in rows:
        cleaned = _clean_prompt_text(str(r["text"] or ""))
        if len(cleaned) < min_chars or _TRIVIAL_RE.match(cleaned):
            continue
        low_clean = cleaned.lower()
        if any(low_clean.startswith(pref) for pref in _HARNESS_GENERATED_PREFIXES):
            continue
        if "\n" not in cleaned and _BARE_PATH_RE.fullmatch(cleaned):
            continue
        cat = classify_prompt(cleaned)
        if category and cat != category.lower():
            continue

        norm_key = re.sub(r"\s+", " ", cleaned.lower())[:140]
        edited_cnt = len(json.loads(r["files_edited_json"] or "[]"))
        pinned = bool(r["pinned"])
        err_cnt = int(r["error_count"] or 0)

        # Deterministic signal score (higher = clearer, more reusable engineering prompt)
        score = 50
        if 60 <= len(cleaned) <= 700:
            score += 18
        elif len(cleaned) > 700:
            score += 8
        if int(r["turn_index"]) == 0:
            score += 12
        if edited_cnt > 0:
            score += min(12, edited_cnt * 3)
        if pinned:
            score += 15
        if err_cnt == 0:
            score += 6
        elif err_cnt > 3:
            score -= 8

        existing = dedup.get(norm_key)
        if existing is not None:
            existing["uses"] += 1
            existing["score"] = min(100, existing["score"] + 4)
            continue

        dedup[norm_key] = {
            "session_id": str(r["session_id"]),
            "agent": str(r["agent"]),
            "project": str(r["project"]),
            "title": redact_str(str(r["title"] or ""), anonymize_home=True),
            "turn_index": int(r["turn_index"]),
            "updated_at": str(r["updated_at"] or ""),
            "category": cat,
            "pinned": pinned,
            "uses": 1,
            "score": min(100, max(1, score)),
            "prompt": cleaned[:1600],
        }

    ranked = sorted(
        dedup.values(),
        key=lambda x: (-x["score"], -x["uses"], x["updated_at"]),
    )
    # Break score ties by most recent updated_at descending
    ranked.sort(key=lambda x: (-x["score"], -x["uses"], -(len(x["updated_at"]) > 0)))
    return ranked[:limit]


def format_prompts_markdown(items: list[dict[str, Any]]) -> str:
    """Render extracted prompts as a clean, copy-ready Markdown prompt library."""
    if not items:
        return "# Prompt Library\n\nNo matching prompts found.\n"
    lines = [
        f"# Cross-Agent Prompt Library ({len(items)} high-signal prompts)",
        "",
        "_Auto-extracted and secret-redacted by `session-loom` — zero LLM API calls._",
        "",
    ]
    for i, it in enumerate(items, 1):
        star = "★ " if it.get("pinned") else ""
        uses_str = f" · reused {it['uses']}x" if it.get("uses", 1) > 1 else ""
        lines.append(
            f"## {i}. {star}[{it['category']}] `{it['agent']}` · `{it['project']}` "
            f"(score {it['score']}{uses_str})"
        )
        lines.append("")
        lines.append("```text")
        lines.append(it["prompt"])
        lines.append("```")
        lines.append("")
    return "\n".join(lines)
