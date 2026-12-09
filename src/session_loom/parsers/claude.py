"""Parser for Claude Code JSONL transcripts (~/.claude/projects/*/*.jsonl)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..models import Session, TokenUsage, ToolCall, Turn
from .common import (
    detect_error_output,
    finalize_session,
    make_tool_call,
    normalize_timestamp,
    preview_text,
)


def _extract_tool_result_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text") or ""))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(p for p in parts if p)
    return ""


def parse_claude_session(path: Path) -> Session | None:
    """Parse a Claude Code session JSONL file."""
    session_id = path.stem
    title = ""
    cwd = ""
    git_branch = ""
    model = ""
    turns: list[Turn] = []
    tool_calls_by_id: dict[str, ToolCall] = {}

    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None

    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue

        rtype = obj.get("type")
        if obj.get("sessionId"):
            session_id = str(obj["sessionId"])
        if obj.get("cwd") and not cwd:
            cwd = str(obj["cwd"])
        if obj.get("gitBranch") and not git_branch:
            git_branch = str(obj["gitBranch"])

        if rtype == "ai-title" and obj.get("aiTitle"):
            title = str(obj["aiTitle"]).strip()
            continue

        if rtype not in ("user", "assistant"):
            continue
        if obj.get("isSidechain") is True:
            continue

        ts = normalize_timestamp(obj.get("timestamp"))
        msg = obj.get("message")
        if not isinstance(msg, dict):
            continue

        content = msg.get("content")
        if rtype == "user":
            if isinstance(content, str):
                text = content.strip()
                if text and not obj.get("isMeta"):
                    turns.append(Turn(index=0, role="user", timestamp=ts, text=text))
            elif isinstance(content, list):
                user_texts: list[str] = []
                for item in content:
                    if not isinstance(item, dict):
                        continue
                    itype = item.get("type")
                    if itype == "text":
                        t = str(item.get("text") or "").strip()
                        if t:
                            user_texts.append(t)
                    elif itype == "tool_result":
                        tid = str(item.get("tool_use_id") or "")
                        out_text = _extract_tool_result_text(item.get("content"))
                        is_err = bool(item.get("is_error")) or detect_error_output(out_text)
                        if tid and tid in tool_calls_by_id:
                            tc = tool_calls_by_id[tid]
                            tc.output_preview = preview_text(out_text, 400)
                            tc.is_error = tc.is_error or is_err
                if user_texts and not obj.get("isMeta"):
                    turns.append(
                        Turn(index=0, role="user", timestamp=ts, text="\n".join(user_texts))
                    )

        elif rtype == "assistant":
            m_name = str(msg.get("model") or "")
            if m_name and m_name != "<synthetic>":
                model = m_name

            u_raw = msg.get("usage") if isinstance(msg.get("usage"), dict) else {}
            usage = TokenUsage(
                input_tokens=int(u_raw.get("input_tokens") or 0),
                output_tokens=int(u_raw.get("output_tokens") or 0),
                cache_read_tokens=int(u_raw.get("cache_read_input_tokens") or 0),
                cache_write_tokens=int(u_raw.get("cache_creation_input_tokens") or 0),
            )

            texts: list[str] = []
            thinkings: list[str] = []
            tcs: list[ToolCall] = []
            if isinstance(content, list):
                for item in content:
                    if not isinstance(item, dict):
                        continue
                    itype = item.get("type")
                    if itype == "text":
                        t = str(item.get("text") or "").strip()
                        if t:
                            texts.append(t)
                    elif itype == "thinking":
                        th = str(item.get("thinking") or "").strip()
                        if th:
                            thinkings.append(th)
                    elif itype == "tool_use":
                        tid = str(item.get("id") or "")
                        tc = make_tool_call(
                            name=str(item.get("name") or "tool"),
                            raw_args=item.get("input"),
                            call_id=tid,
                        )
                        tcs.append(tc)
                        if tid:
                            tool_calls_by_id[tid] = tc
            elif isinstance(content, str) and content.strip():
                texts.append(content.strip())

            if texts or thinkings or tcs or usage.total_tokens > 0:
                turns.append(
                    Turn(
                        index=0,
                        role="assistant",
                        timestamp=ts,
                        text="\n\n".join(texts),
                        thinking="\n".join(thinkings),
                        model=m_name if m_name != "<synthetic>" else "",
                        usage=usage,
                        tool_calls=tcs,
                    )
                )

    if not turns:
        return None

    # Claude project directory names encode the path like -Users-name-repo
    fallback_project = path.parent.name.lstrip("-").split("-")[-1] if path.parent.name else ""
    session = Session(
        id=f"claude:{session_id}",
        agent="claude",
        source_path=str(path),
        title=title,
        project="" if cwd else fallback_project,
        cwd=cwd,
        git_branch=git_branch,
        model=model,
        turns=turns,
    )
    return finalize_session(session, path)
