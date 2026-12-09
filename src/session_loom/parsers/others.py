"""Parsers for Antigravity, Gemini CLI, Pi, Hermes, and OpenCode sessions."""

from __future__ import annotations

import json
import sqlite3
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


def parse_antigravity_session(path: Path) -> Session | None:
    """Parse an Antigravity conversation transcript (~/.gemini/antigravity/brain/<id>/.system_generated/logs/transcript.jsonl)."""
    # Parent hierarchy: .../<conv_id>/.system_generated/logs/transcript.jsonl
    parts = path.parts
    conv_id = path.stem
    if ".system_generated" in parts:
        idx = parts.index(".system_generated")
        if idx >= 1:
            conv_id = parts[idx - 1]

    turns: list[Turn] = []
    model = ""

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

        etype = obj.get("type")
        ts = normalize_timestamp(obj.get("created_at"))
        if etype == "USER_INPUT":
            text = str(obj.get("content") or "").strip()
            if text:
                turns.append(Turn(index=0, role="user", timestamp=ts, text=text))
        elif etype == "PLANNER_RESPONSE":
            m = str(obj.get("model") or "")
            if m:
                model = m
            tcs: list[ToolCall] = []
            for tc_raw in obj.get("tool_calls") or []:
                if isinstance(tc_raw, dict):
                    tcs.append(
                        make_tool_call(
                            name=str(tc_raw.get("name") or "tool"),
                            raw_args=tc_raw.get("args"),
                        )
                    )
            usage = TokenUsage(
                input_tokens=int(obj.get("input_tokens") or 0),
                output_tokens=int(obj.get("output_tokens") or 0),
                cache_read_tokens=int(obj.get("cache_read_tokens") or 0),
            )
            text = str(obj.get("response") or obj.get("content") or "").strip()
            thinking = str(obj.get("thinking") or "").strip()
            if text or thinking or tcs or usage.total_tokens > 0:
                turns.append(
                    Turn(
                        index=0,
                        role="assistant",
                        timestamp=ts,
                        text=text,
                        thinking=thinking,
                        model=m,
                        usage=usage,
                        tool_calls=tcs,
                    )
                )
        elif etype == "GENERIC":
            # Tool output or assistant reply in Antigravity logs
            content = str(obj.get("content") or "").strip()
            if content and turns and turns[-1].role == "assistant" and turns[-1].tool_calls:
                last_tc = turns[-1].tool_calls[-1]
                if not last_tc.output_preview:
                    last_tc.output_preview = preview_text(content, 400)
                    last_tc.is_error = last_tc.is_error or detect_error_output(content)

    if not turns:
        return None

    session = Session(
        id=f"antigravity:{conv_id}",
        agent="antigravity",
        source_path=str(path),
        model=model,
        turns=turns,
    )
    return finalize_session(session, path)


def parse_gemini_cli_session(path: Path) -> Session | None:
    """Parse Gemini CLI JSONL or JSON chat session (~/.gemini/tmp/**/chats/session-*.jsonl|.json)."""
    session_id = path.stem
    model = ""
    turns: list[Turn] = []

    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    records: list[dict[str, Any]] = []
    if path.suffix == ".json":
        try:
            doc = json.loads(raw_text)
            if isinstance(doc, dict):
                if doc.get("sessionId"):
                    session_id = str(doc["sessionId"])
                for m in doc.get("messages") or []:
                    if isinstance(m, dict):
                        records.append(m)
        except json.JSONDecodeError:
            return None
    else:
        for line in raw_text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            if obj.get("sessionId") and not obj.get("type"):
                session_id = str(obj["sessionId"])
            elif "$set" in obj and isinstance(obj["$set"], dict):
                for m in obj["$set"].get("messages") or []:
                    if isinstance(m, dict):
                        records.append(m)
            elif obj.get("type") in ("user", "gemini"):
                records.append(obj)

    for rec in records:
        rtype = rec.get("type")
        ts = normalize_timestamp(rec.get("timestamp"))
        if rtype == "user":
            content = rec.get("content")
            if isinstance(content, list):
                text = "\n".join(
                    str(c.get("text") or "") for c in content if isinstance(c, dict)
                ).strip()
            else:
                text = str(content or "").strip()
            if text:
                turns.append(Turn(index=0, role="user", timestamp=ts, text=text))
        elif rtype == "gemini":
            m = str(rec.get("model") or "")
            if m:
                model = m
            text = str(rec.get("content") or "").strip()
            thoughts_list = rec.get("thoughts") or []
            thinking = "\n".join(
                f"{th.get('subject', '')}: {th.get('description', '')}".strip(": ")
                for th in thoughts_list
                if isinstance(th, dict)
            )
            toks = rec.get("tokens") if isinstance(rec.get("tokens"), dict) else {}
            usage = TokenUsage(
                input_tokens=int(toks.get("input") or 0),
                output_tokens=int(toks.get("output") or 0),
                cache_read_tokens=int(toks.get("cached") or 0),
                reasoning_tokens=int(toks.get("thoughts") or 0),
            )
            tcs: list[ToolCall] = []
            for tc_raw in rec.get("toolCalls") or []:
                if isinstance(tc_raw, dict):
                    tcs.append(
                        make_tool_call(
                            name=str(tc_raw.get("name") or "tool"),
                            raw_args=tc_raw.get("args"),
                            call_id=str(tc_raw.get("id") or ""),
                            output=str(tc_raw.get("result") or ""),
                            is_error=str(tc_raw.get("status") or "").lower() == "error",
                        )
                    )
            if text or thinking or tcs or usage.total_tokens > 0:
                turns.append(
                    Turn(
                        index=0,
                        role="assistant",
                        timestamp=ts,
                        text=text,
                        thinking=thinking,
                        model=m,
                        usage=usage,
                        tool_calls=tcs,
                    )
                )

    if not turns:
        return None

    session = Session(
        id=f"gemini:{session_id}",
        agent="gemini",
        source_path=str(path),
        model=model,
        turns=turns,
    )
    return finalize_session(session, path)


def parse_pi_session(path: Path) -> Session | None:
    """Parse Pi coding agent JSONL session (~/.pi/**/sessions/**/*.jsonl)."""
    session_id = path.stem
    title = ""
    cwd = ""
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
        ts = normalize_timestamp(obj.get("timestamp"))
        if rtype == "session":
            if obj.get("id"):
                session_id = str(obj["id"])
            if obj.get("cwd"):
                cwd = str(obj["cwd"])
        elif rtype == "session_info" and obj.get("name"):
            title = str(obj["name"]).strip()
        elif rtype == "model_change" and obj.get("modelId"):
            model = str(obj["modelId"])
        elif rtype == "message":
            msg = obj.get("message")
            if not isinstance(msg, dict):
                continue
            role = str(msg.get("role") or "")
            content = msg.get("content")
            if role == "user":
                if isinstance(content, list):
                    text = "\n".join(
                        str(c.get("text") or "")
                        for c in content
                        if isinstance(c, dict) and c.get("type") == "text"
                    ).strip()
                else:
                    text = str(content or "").strip()
                if text:
                    turns.append(Turn(index=0, role="user", timestamp=ts, text=text))
            elif role == "assistant":
                m = str(msg.get("model") or model)
                if m:
                    model = m
                texts: list[str] = []
                thinkings: list[str] = []
                tcs: list[ToolCall] = []
                if isinstance(content, list):
                    for item in content:
                        if not isinstance(item, dict):
                            continue
                        itype = item.get("type")
                        if itype == "text" and item.get("text"):
                            texts.append(str(item["text"]).strip())
                        elif itype == "thinking" and item.get("thinking"):
                            thinkings.append(str(item["thinking"]).strip())
                        elif itype == "toolCall":
                            cid = str(item.get("id") or "")
                            tc = make_tool_call(
                                name=str(item.get("name") or "tool"),
                                raw_args=item.get("arguments"),
                                call_id=cid,
                            )
                            tcs.append(tc)
                            if cid:
                                tool_calls_by_id[cid] = tc
                u_raw = msg.get("usage") if isinstance(msg.get("usage"), dict) else {}
                usage = TokenUsage(
                    input_tokens=int(u_raw.get("input") or 0),
                    output_tokens=int(u_raw.get("output") or 0),
                    cache_read_tokens=int(u_raw.get("cacheRead") or 0),
                    cache_write_tokens=int(u_raw.get("cacheWrite") or 0),
                    reasoning_tokens=int(u_raw.get("reasoning") or 0),
                )
                if texts or thinkings or tcs or usage.total_tokens > 0:
                    turns.append(
                        Turn(
                            index=0,
                            role="assistant",
                            timestamp=ts,
                            text="\n\n".join(texts),
                            thinking="\n".join(thinkings),
                            model=m,
                            usage=usage,
                            tool_calls=tcs,
                        )
                    )
            elif role == "toolResult":
                cid = str(msg.get("toolCallId") or "")
                out_str = ""
                if isinstance(content, list):
                    out_str = "\n".join(
                        str(c.get("text") or "") for c in content if isinstance(c, dict)
                    )
                elif isinstance(content, str):
                    out_str = content
                is_err = bool(msg.get("isError")) or detect_error_output(out_str)
                if cid and cid in tool_calls_by_id:
                    tc = tool_calls_by_id[cid]
                    tc.output_preview = preview_text(out_str, 400)
                    tc.is_error = tc.is_error or is_err

    if not turns:
        return None

    session = Session(
        id=f"pi:{session_id}",
        agent="pi",
        source_path=str(path),
        title=title,
        cwd=cwd,
        model=model,
        turns=turns,
    )
    return finalize_session(session, path)


def parse_hermes_db(db_path: Path, limit: int = 200) -> list[Session]:
    """Read Hermes Agent sessions read-only from ~/.hermes/state.db."""
    if not db_path.exists():
        return []
    sessions: list[Session] = []
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
    except sqlite3.Error:
        return []

    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "sessions" not in tables or "messages" not in tables:
            return []

        sess_cols = {r[1] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()}
        msg_cols = {r[1] for r in conn.execute("PRAGMA table_info(messages)").fetchall()}

        wanted_sess = [
            c
            for c in (
                "id",
                "title",
                "display_name",
                "model",
                "cwd",
                "git_branch",
                "started_at",
                "ended_at",
                "last_activity_at",
                "input_tokens",
                "output_tokens",
                "cache_read_tokens",
                "cache_write_tokens",
                "reasoning_tokens",
                "estimated_cost_usd",
            )
            if c in sess_cols
        ]
        order_col = "started_at" if "started_at" in sess_cols else "id"
        rows = conn.execute(
            f"SELECT {', '.join(wanted_sess)} FROM sessions ORDER BY {order_col} DESC LIMIT ?",
            (limit,),
        ).fetchall()

        wanted_msg = [
            c
            for c in (
                "role",
                "content",
                "tool_call_id",
                "tool_calls",
                "tool_name",
                "timestamp",
                "reasoning",
                "reasoning_content",
            )
            if c in msg_cols
        ]

        st = db_path.stat()
        for row in rows:
            sid = str(row["id"])
            mrows = conn.execute(
                f"SELECT {', '.join(wanted_msg)} FROM messages WHERE session_id = ? ORDER BY id ASC",
                (sid,),
            ).fetchall()
            turns: list[Turn] = []
            tool_calls_by_id: dict[str, ToolCall] = {}

            for mr in mrows:
                role = str(mr["role"] or "")
                ts = normalize_timestamp(mr["timestamp"]) if "timestamp" in msg_cols else ""
                content = str(mr["content"] or "").strip() if "content" in msg_cols else ""
                if role == "user" and content:
                    turns.append(Turn(index=0, role="user", timestamp=ts, text=content))
                elif role == "assistant":
                    tcs: list[ToolCall] = []
                    raw_tcs = mr["tool_calls"] if "tool_calls" in msg_cols else None
                    if raw_tcs:
                        try:
                            parsed_tcs = (
                                json.loads(raw_tcs) if isinstance(raw_tcs, str) else raw_tcs
                            )
                        except json.JSONDecodeError:
                            parsed_tcs = []
                        if isinstance(parsed_tcs, list):
                            for item in parsed_tcs:
                                if not isinstance(item, dict):
                                    continue
                                fn = item.get("function") if isinstance(item.get("function"), dict) else item
                                cid = str(item.get("id") or "")
                                tc = make_tool_call(
                                    name=str(fn.get("name") or "tool"),
                                    raw_args=fn.get("arguments") or fn.get("args"),
                                    call_id=cid,
                                )
                                tcs.append(tc)
                                if cid:
                                    tool_calls_by_id[cid] = tc
                    reasoning = ""
                    if "reasoning_content" in msg_cols and mr["reasoning_content"]:
                        reasoning = str(mr["reasoning_content"])
                    elif "reasoning" in msg_cols and mr["reasoning"]:
                        reasoning = str(mr["reasoning"])
                    if content or reasoning or tcs:
                        turns.append(
                            Turn(
                                index=0,
                                role="assistant",
                                timestamp=ts,
                                text=content,
                                thinking=reasoning,
                                model=str(row["model"] or "") if "model" in sess_cols else "",
                                tool_calls=tcs,
                            )
                        )
                elif role == "tool":
                    cid = str(mr["tool_call_id"] or "") if "tool_call_id" in msg_cols else ""
                    if cid and cid in tool_calls_by_id:
                        tc = tool_calls_by_id[cid]
                        tc.output_preview = preview_text(content, 400)
                        tc.is_error = tc.is_error or detect_error_output(content)

            if not turns:
                continue

            usage = TokenUsage(
                input_tokens=int(row["input_tokens"] or 0) if "input_tokens" in sess_cols else 0,
                output_tokens=int(row["output_tokens"] or 0) if "output_tokens" in sess_cols else 0,
                cache_read_tokens=int(row["cache_read_tokens"] or 0)
                if "cache_read_tokens" in sess_cols
                else 0,
                cache_write_tokens=int(row["cache_write_tokens"] or 0)
                if "cache_write_tokens" in sess_cols
                else 0,
                reasoning_tokens=int(row["reasoning_tokens"] or 0)
                if "reasoning_tokens" in sess_cols
                else 0,
            )
            title = ""
            if "title" in sess_cols and row["title"]:
                title = str(row["title"])
            elif "display_name" in sess_cols and row["display_name"]:
                title = str(row["display_name"])

            s = Session(
                id=f"hermes:{sid}",
                agent="hermes",
                source_path=f"{db_path}#{sid}",
                title=title,
                cwd=str(row["cwd"] or "") if "cwd" in sess_cols else "",
                git_branch=str(row["git_branch"] or "") if "git_branch" in sess_cols else "",
                model=str(row["model"] or "") if "model" in sess_cols else "",
                started_at=normalize_timestamp(row["started_at"])
                if "started_at" in sess_cols
                else "",
                updated_at=normalize_timestamp(
                    (row["last_activity_at"] if "last_activity_at" in sess_cols else None)
                    or (row["ended_at"] if "ended_at" in sess_cols else None)
                ),
                file_mtime=st.st_mtime,
                file_size=st.st_size,
                turns=turns,
                usage=usage,
                estimated_cost_usd=float(row["estimated_cost_usd"] or 0.0)
                if "estimated_cost_usd" in sess_cols
                else 0.0,
            )
            sessions.append(finalize_session(s))
    finally:
        conn.close()

    return sessions


def parse_opencode_session(path: Path) -> Session | None:
    """Parse an OpenCode JSON session file (~/.local/share/opencode/storage/session/**/*.json)."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(doc, dict):
        return None

    sid = str(doc.get("id") or path.stem)
    title = str(doc.get("title") or "")
    cwd = str(doc.get("directory") or doc.get("cwd") or "")
    model = str(doc.get("model") or "")
    turns: list[Turn] = []

    messages = doc.get("messages")
    if isinstance(messages, list):
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            role = str(msg.get("role") or "")
            ts = normalize_timestamp(msg.get("timestamp") or msg.get("createdAt"))
            if role not in ("user", "assistant"):
                continue
            text = str(msg.get("content") or msg.get("text") or "").strip()
            tcs: list[ToolCall] = []
            for p in msg.get("parts") or []:
                if not isinstance(p, dict):
                    continue
                if p.get("type") == "text" and p.get("text"):
                    text = (text + "\n" + str(p["text"])).strip()
                elif p.get("type") in ("tool", "tool-invocation"):
                    tcs.append(
                        make_tool_call(
                            name=str(p.get("tool") or p.get("toolName") or "tool"),
                            raw_args=p.get("input") or p.get("args"),
                            output=str(p.get("output") or p.get("result") or ""),
                            is_error=bool(p.get("error")),
                        )
                    )
            toks = msg.get("tokens") if isinstance(msg.get("tokens"), dict) else {}
            usage = TokenUsage(
                input_tokens=int(toks.get("input") or 0),
                output_tokens=int(toks.get("output") or 0),
                cache_read_tokens=int((toks.get("cache") or {}).get("read") or 0)
                if isinstance(toks.get("cache"), dict)
                else 0,
                cache_write_tokens=int((toks.get("cache") or {}).get("write") or 0)
                if isinstance(toks.get("cache"), dict)
                else 0,
            )
            if text or tcs or usage.total_tokens > 0:
                turns.append(
                    Turn(
                        index=0,
                        role=role,
                        timestamp=ts,
                        text=text,
                        model=str(msg.get("modelID") or model),
                        usage=usage,
                        tool_calls=tcs,
                    )
                )

    if not turns:
        return None

    session = Session(
        id=f"opencode:{sid}",
        agent="opencode",
        source_path=str(path),
        title=title,
        cwd=cwd,
        model=model,
        turns=turns,
    )
    return finalize_session(session, path)
