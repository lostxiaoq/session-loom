"""Parser for OpenAI Codex CLI rollout JSONL transcripts (~/.codex/sessions/**/*.jsonl)."""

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


def _extract_codex_message_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                t = item.get("text") or item.get("output_text") or item.get("input_text")
                if isinstance(t, str) and t.strip():
                    parts.append(t.strip())
        return "\n".join(parts)
    return ""


def parse_codex_session(path: Path) -> Session | None:
    """Parse a Codex CLI rollout JSONL session file."""
    session_id = path.stem
    cwd = ""
    model = ""
    turns: list[Turn] = []
    tool_calls_by_id: dict[str, ToolCall] = {}
    session_total_usage = TokenUsage()
    pending_thinking: list[str] = []
    pending_tool_calls: list[ToolCall] = []

    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None

    def _flush_pending(ts: str) -> None:
        nonlocal pending_thinking, pending_tool_calls
        if pending_thinking or pending_tool_calls:
            turns.append(
                Turn(
                    index=0,
                    role="assistant",
                    timestamp=ts,
                    thinking="\n".join(pending_thinking),
                    model=model,
                    tool_calls=list(pending_tool_calls),
                )
            )
            pending_thinking = []
            pending_tool_calls = []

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
        ts = normalize_timestamp(obj.get("timestamp"))
        payload = obj.get("payload")
        if not isinstance(payload, dict):
            continue

        if rtype == "session_meta":
            sid = payload.get("id") or payload.get("session_id")
            if sid:
                session_id = str(sid)
            if payload.get("cwd"):
                cwd = str(payload["cwd"])
            continue

        if rtype == "turn_context":
            if payload.get("cwd") and not cwd:
                cwd = str(payload["cwd"])
            if payload.get("model"):
                model = str(payload["model"])
            continue

        if rtype == "event_msg":
            etype = payload.get("type")
            if etype == "token_count":
                info = payload.get("info")
                if isinstance(info, dict):
                    tot = info.get("total_token_usage")
                    if isinstance(tot, dict):
                        session_total_usage = TokenUsage(
                            input_tokens=int(tot.get("input_tokens") or 0),
                            output_tokens=int(tot.get("output_tokens") or 0),
                            cache_read_tokens=int(tot.get("cached_input_tokens") or 0),
                            cache_write_tokens=int(tot.get("cache_write_input_tokens") or 0),
                            reasoning_tokens=int(tot.get("reasoning_output_tokens") or 0),
                        )
                    last = info.get("last_token_usage")
                    if (
                        isinstance(last, dict)
                        and turns
                        and turns[-1].role == "assistant"
                        and turns[-1].usage.total_tokens == 0
                    ):
                            turns[-1].usage = TokenUsage(
                                input_tokens=int(last.get("input_tokens") or 0),
                                output_tokens=int(last.get("output_tokens") or 0),
                                cache_read_tokens=int(last.get("cached_input_tokens") or 0),
                                cache_write_tokens=int(last.get("cache_write_input_tokens") or 0),
                                reasoning_tokens=int(last.get("reasoning_output_tokens") or 0),
                            )
            elif etype == "thread_settings_applied":
                settings = payload.get("thread_settings")
                if isinstance(settings, dict) and settings.get("model"):
                    model = str(settings["model"])
            continue

        if rtype != "response_item":
            continue

        ptype = payload.get("type")
        if ptype == "reasoning":
            summary = payload.get("summary")
            if isinstance(summary, list):
                for s in summary:
                    if isinstance(s, dict) and s.get("text"):
                        pending_thinking.append(str(s["text"]).strip())
        elif ptype in ("function_call", "custom_tool_call"):
            cid = str(payload.get("call_id") or payload.get("id") or "")
            raw_args = payload.get("arguments") if ptype == "function_call" else payload.get("input")
            tc = make_tool_call(
                name=str(payload.get("name") or "tool"),
                raw_args=raw_args,
                call_id=cid,
            )
            pending_tool_calls.append(tc)
            if cid:
                tool_calls_by_id[cid] = tc
        elif ptype in ("function_call_output", "custom_tool_call_output"):
            cid = str(payload.get("call_id") or "")
            out_raw = payload.get("output")
            out_str = out_raw if isinstance(out_raw, str) else json.dumps(out_raw, ensure_ascii=False)
            if cid and cid in tool_calls_by_id:
                tc = tool_calls_by_id[cid]
                tc.output_preview = preview_text(out_str, 400)
                tc.is_error = tc.is_error or detect_error_output(out_str)
        elif ptype == "message":
            role = str(payload.get("role") or "")
            text = _extract_codex_message_text(payload.get("content"))
            if role == "user":
                _flush_pending(ts)
                # Skip huge Codex injected AGENTS/environment boilerplate blocks
                if text and not text.startswith("# AGENTS.md instructions") and not text.startswith("<environment_context>"):
                    turns.append(Turn(index=0, role="user", timestamp=ts, text=text))
            elif role == "assistant":
                turns.append(
                    Turn(
                        index=0,
                        role="assistant",
                        timestamp=ts,
                        text=text,
                        thinking="\n".join(pending_thinking),
                        model=model,
                        tool_calls=list(pending_tool_calls),
                    )
                )
                pending_thinking = []
                pending_tool_calls = []

    _flush_pending("")
    if not turns:
        return None

    session = Session(
        id=f"codex:{session_id}",
        agent="codex",
        source_path=str(path),
        cwd=cwd,
        model=model,
        turns=turns,
        usage=session_total_usage,
    )
    return finalize_session(session, path)
