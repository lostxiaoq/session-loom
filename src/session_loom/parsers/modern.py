"""Parsers for Block Goose (SQLite + legacy JSONL) and Charmbracelet Crush (SQLite)."""

from __future__ import annotations

import contextlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from ..models import Session, TokenUsage, ToolCall, Turn
from .common import finalize_session, make_tool_call, normalize_timestamp


def _open_sqlite_readonly(db_path: Path) -> sqlite3.Connection | None:
    """Open a local SQLite database strictly read-only so active agents are never locked."""
    uri_base = f"file:{db_path.as_posix()}?mode=ro"
    for suffix in ("", "&immutable=1"):
        try:
            conn = sqlite3.connect(uri_base + suffix, uri=True, timeout=2.0)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error:
            continue
    return None


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    try:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    except sqlite3.Error:
        return set()
    return {str(r[1]) for r in rows}


def _parse_goose_content_blocks(
    raw_content: Any,
) -> tuple[str, str, list[tuple[str, ToolCall]], list[tuple[str, str, bool]]]:
    """Extract (text, thinking, [(call_id, ToolCall)], [(call_id, output, is_error)]) from Goose content."""
    if isinstance(raw_content, str):
        try:
            parsed = json.loads(raw_content)
        except json.JSONDecodeError:
            return raw_content.strip(), "", [], []
    else:
        parsed = raw_content

    if isinstance(parsed, str):
        return parsed.strip(), "", [], []
    if not isinstance(parsed, list):
        return "", "", [], []

    texts: list[str] = []
    thinks: list[str] = []
    calls: list[tuple[str, ToolCall]] = []
    results: list[tuple[str, str, bool]] = []

    for block in parsed:
        if isinstance(block, str):
            if block.strip():
                texts.append(block.strip())
            continue
        if not isinstance(block, dict):
            continue
        btype = str(block.get("type") or "").strip()

        if btype == "text":
            t = str(block.get("text") or "").strip()
            if t:
                texts.append(t)
        elif btype in ("thinking", "reasoning"):
            th = str(block.get("thinking") or block.get("text") or "").strip()
            if th:
                thinks.append(th)
        elif btype == "toolRequest":
            call_id = str(block.get("id") or "")
            tc_wrap = block.get("toolCall") if isinstance(block.get("toolCall"), dict) else {}
            val = tc_wrap.get("value") if isinstance(tc_wrap.get("value"), dict) else tc_wrap
            name = str(val.get("name") or block.get("name") or "tool")
            args = val.get("arguments") if "arguments" in val else block.get("arguments")
            calls.append((call_id, make_tool_call(name=name, raw_args=args)))
        elif btype == "toolResponse":
            call_id = str(block.get("id") or "")
            tr_wrap = block.get("toolResult") if isinstance(block.get("toolResult"), dict) else {}
            status = str(tr_wrap.get("status") or "").lower()
            is_err = status in ("error", "err", "failed") or bool(block.get("isError"))
            val = tr_wrap.get("value")
            out_parts: list[str] = []
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, dict):
                        if item.get("text"):
                            out_parts.append(str(item["text"]))
                        elif isinstance(item.get("content"), dict) and item["content"].get("text"):
                            out_parts.append(str(item["content"]["text"]))
                    elif isinstance(item, str):
                        out_parts.append(item)
            elif isinstance(val, dict):
                if val.get("text"):
                    out_parts.append(str(val["text"]))
                elif val.get("content") and isinstance(val["content"], list):
                    for c in val["content"]:
                        if isinstance(c, dict) and c.get("text"):
                            out_parts.append(str(c["text"]))
            elif isinstance(val, str):
                out_parts.append(val)
            elif tr_wrap.get("error"):
                is_err = True
                out_parts.append(str(tr_wrap["error"]))
            results.append((call_id, "\n".join(out_parts).strip(), is_err))

    return "\n".join(texts).strip(), "\n".join(thinks).strip(), calls, results


def parse_goose_db(db_path: Path) -> list[Session]:
    """Parse Block Goose SQLite sessions (`~/.local/share/goose/sessions/sessions.db`)."""
    conn = _open_sqlite_readonly(db_path)
    if conn is None:
        return []
    try:
        st = db_path.stat()
    except OSError:
        conn.close()
        return []

    sessions: list[Session] = []
    try:
        sess_cols = _table_columns(conn, "sessions")
        msg_cols = _table_columns(conn, "messages")
        if not {"id"}.issubset(sess_cols) or not {"session_id", "role", "content_json"}.issubset(
            msg_cols
        ):
            return []

        s_rows = conn.execute("SELECT * FROM sessions ORDER BY updated_at DESC").fetchall()
        for row in s_rows:
            sid = str(row["id"])
            m_rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY id ASC",
                (sid,),
            ).fetchall()

            turns: list[Turn] = []
            pending_calls: dict[str, ToolCall] = {}
            model = ""

            for mr in m_rows:
                role_raw = str(mr["role"] or "").lower()
                role = "user" if role_raw == "user" else "assistant"
                ts = normalize_timestamp(
                    (mr["created_timestamp"] if "created_timestamp" in msg_cols else None)
                    or (mr["timestamp"] if "timestamp" in msg_cols else None)
                )
                text, thinking, calls, results = _parse_goose_content_blocks(mr["content_json"])

                # Attach tool responses back to their originating tool requests
                for cid, out, is_err in results:
                    if cid and cid in pending_calls:
                        tc = pending_calls[cid]
                        if out and not tc.output_preview:
                            tc.output_preview = out[:320]
                        if is_err:
                            tc.is_error = True

                tcs: list[ToolCall] = []
                for cid, tc in calls:
                    tcs.append(tc)
                    if cid:
                        pending_calls[cid] = tc

                tok_count = int(mr["tokens"] or 0) if "tokens" in msg_cols and mr["tokens"] else 0
                usage = (
                    TokenUsage(output_tokens=tok_count)
                    if role == "assistant" and tok_count > 0
                    else TokenUsage(input_tokens=tok_count)
                    if tok_count > 0
                    else TokenUsage()
                )

                if "metadata_json" in msg_cols and mr["metadata_json"]:
                    with contextlib.suppress(json.JSONDecodeError):
                        meta = json.loads(mr["metadata_json"])
                        if isinstance(meta, dict) and meta.get("model") and not model:
                            model = str(meta["model"])

                if text or thinking or tcs:
                    turns.append(
                        Turn(
                            index=0,
                            role=role,
                            timestamp=ts,
                            text=text,
                            thinking=thinking,
                            model=model if role == "assistant" else "",
                            usage=usage,
                            tool_calls=tcs,
                        )
                    )

            if not turns:
                continue

            title = ""
            if "name" in sess_cols and row["name"]:
                title = str(row["name"]).strip()
            elif "description" in sess_cols and row["description"]:
                title = str(row["description"]).strip()

            cwd = str(row["working_dir"] or "") if "working_dir" in sess_cols else ""
            s = Session(
                id=f"goose:{sid}",
                agent="goose",
                source_path=f"{db_path}#{sid}",
                title=title,
                cwd=cwd,
                model=model,
                started_at=normalize_timestamp(row["created_at"])
                if "created_at" in sess_cols
                else "",
                updated_at=normalize_timestamp(row["updated_at"])
                if "updated_at" in sess_cols
                else "",
                file_mtime=st.st_mtime,
                file_size=st.st_size,
                turns=turns,
            )
            sessions.append(finalize_session(s))
    finally:
        conn.close()

    return sessions


def parse_goose_jsonl(path: Path) -> Session | None:
    """Parse legacy Block Goose JSONL session files (`~/.local/share/goose/sessions/*.jsonl`)."""
    try:
        raw_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None

    title = ""
    cwd = ""
    turns: list[Turn] = []
    pending_calls: dict[str, ToolCall] = {}

    for line in raw_lines:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue

        # First line in legacy Goose JSONL is metadata header (description / working_dir)
        if "role" not in obj and ("working_dir" in obj or "description" in obj):
            if obj.get("description") and not title:
                title = str(obj["description"]).strip()
            if obj.get("working_dir") and not cwd:
                cwd = str(obj["working_dir"]).strip()
            continue

        role_raw = str(obj.get("role") or "").lower()
        if role_raw not in ("user", "assistant"):
            continue
        ts = normalize_timestamp(obj.get("created") or obj.get("timestamp"))
        text, thinking, calls, results = _parse_goose_content_blocks(obj.get("content"))

        for cid, out, is_err in results:
            if cid and cid in pending_calls:
                tc = pending_calls[cid]
                if out and not tc.output_preview:
                    tc.output_preview = out[:320]
                if is_err:
                    tc.is_error = True

        tcs: list[ToolCall] = []
        for cid, tc in calls:
            tcs.append(tc)
            if cid:
                pending_calls[cid] = tc

        if text or thinking or tcs:
            turns.append(
                Turn(
                    index=0,
                    role=role_raw,
                    timestamp=ts,
                    text=text,
                    thinking=thinking,
                    tool_calls=tcs,
                )
            )

    if not turns:
        return None

    return finalize_session(
        Session(
            id=f"goose:{path.stem}",
            agent="goose",
            source_path=str(path),
            title=title,
            cwd=cwd,
            turns=turns,
        ),
        path,
    )


def parse_goose_source(path: Path) -> list[Session]:
    if path.suffix.lower() == ".jsonl":
        s = parse_goose_jsonl(path)
        return [s] if s else []
    return parse_goose_db(path)


def parse_crush_db(db_path: Path) -> list[Session]:
    """Parse Charmbracelet Crush SQLite sessions (`.crush/crush.db` or `~/.local/share/crush/crush.db`)."""
    conn = _open_sqlite_readonly(db_path)
    if conn is None:
        return []
    try:
        st = db_path.stat()
    except OSError:
        conn.close()
        return []

    # Infer workspace cwd when db lives in `<project>/.crush/crush.db`
    inferred_cwd = str(db_path.parent.parent) if db_path.parent.name == ".crush" else ""

    sessions: list[Session] = []
    try:
        sess_cols = _table_columns(conn, "sessions")
        msg_cols = _table_columns(conn, "messages")
        if not {"id", "title"}.issubset(sess_cols) or not {"session_id", "role", "parts"}.issubset(
            msg_cols
        ):
            return []

        s_rows = conn.execute("SELECT * FROM sessions ORDER BY updated_at DESC").fetchall()
        for row in s_rows:
            sid = str(row["id"])
            m_rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at ASC",
                (sid,),
            ).fetchall()

            turns: list[Turn] = []
            pending_calls: dict[str, ToolCall] = {}
            model = ""

            for mr in m_rows:
                role_raw = str(mr["role"] or "").lower()
                if role_raw not in ("user", "assistant", "tool"):
                    continue
                ts = normalize_timestamp(mr["created_at"] if "created_at" in msg_cols else None)
                m_model = str(mr["model"] or "") if "model" in msg_cols and mr["model"] else ""
                if m_model and not model:
                    model = m_model

                try:
                    parts = json.loads(mr["parts"] or "[]")
                except json.JSONDecodeError:
                    parts = []
                if not isinstance(parts, list):
                    parts = []

                texts: list[str] = []
                thinks: list[str] = []
                tcs: list[ToolCall] = []

                for part in parts:
                    if not isinstance(part, dict):
                        continue
                    ptype = str(part.get("type") or "").lower()
                    data = part.get("data") if isinstance(part.get("data"), dict) else part

                    if ptype == "text":
                        txt = str(data.get("text") or "").strip()
                        if txt:
                            texts.append(txt)
                    elif ptype in ("reasoning", "thinking"):
                        th = str(data.get("thinking") or data.get("text") or "").strip()
                        if th:
                            thinks.append(th)
                    elif ptype in ("tool_call", "tool-invocation", "tool_use"):
                        cid = str(data.get("id") or "")
                        name = str(data.get("name") or data.get("toolName") or "tool")
                        raw_args = data.get("input") or data.get("arguments") or data.get("args")
                        if isinstance(raw_args, str):
                            with contextlib.suppress(json.JSONDecodeError):
                                raw_args = json.loads(raw_args)
                        tc = make_tool_call(name=name, raw_args=raw_args)
                        tcs.append(tc)
                        if cid:
                            pending_calls[cid] = tc
                    elif ptype in ("tool_result", "tool-result"):
                        cid = str(data.get("tool_call_id") or data.get("id") or "")
                        out = str(data.get("content") or data.get("output") or "").strip()
                        is_err = bool(data.get("is_error") or data.get("isError"))
                        if cid and cid in pending_calls:
                            tc = pending_calls[cid]
                            if out and not tc.output_preview:
                                tc.output_preview = out[:320]
                            if is_err:
                                tc.is_error = True

                if role_raw == "tool" and not texts and not tcs:
                    continue

                text_str = "\n".join(texts).strip()
                think_str = "\n".join(thinks).strip()
                if text_str or think_str or tcs:
                    turns.append(
                        Turn(
                            index=0,
                            role="user" if role_raw == "user" else "assistant",
                            timestamp=ts,
                            text=text_str,
                            thinking=think_str,
                            model=m_model if role_raw == "assistant" else "",
                            tool_calls=tcs,
                        )
                    )

            if not turns:
                continue

            usage = TokenUsage(
                input_tokens=int(row["prompt_tokens"] or 0) if "prompt_tokens" in sess_cols else 0,
                output_tokens=int(row["completion_tokens"] or 0)
                if "completion_tokens" in sess_cols
                else 0,
            )
            cost = float(row["cost"] or 0.0) if "cost" in sess_cols and row["cost"] else 0.0

            s = Session(
                id=f"crush:{sid}",
                agent="crush",
                source_path=f"{db_path}#{sid}",
                title=str(row["title"] or "").strip(),
                cwd=inferred_cwd,
                model=model,
                started_at=normalize_timestamp(row["created_at"])
                if "created_at" in sess_cols
                else "",
                updated_at=normalize_timestamp(row["updated_at"])
                if "updated_at" in sess_cols
                else "",
                file_mtime=st.st_mtime,
                file_size=st.st_size,
                turns=turns,
                usage=usage,
                estimated_cost_usd=cost,
            )
            sessions.append(finalize_session(s))
    finally:
        conn.close()

    return sessions
