"""Additional parsers for Cursor, Cline / Roo Code, and Aider local session histories."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from ..models import Session, ToolCall, Turn
from .common import (
    detect_error_output,
    finalize_session,
    make_tool_call,
    normalize_timestamp,
    preview_text,
)

_AIDER_SESSION_SPLIT_RE = re.compile(r"^# aider chat started at (.+)$", re.MULTILINE)


def _parse_aider_block(block: str, started: str) -> list[Turn]:
    turns: list[Turn] = []
    current_role = ""
    buf: list[str] = []

    def _flush() -> None:
        nonlocal buf
        text = "\n".join(buf).strip()
        if text and current_role in ("user", "assistant"):
            turns.append(Turn(index=0, role=current_role, timestamp=started, text=text))
        buf = []

    for line in block.splitlines():
        if line.startswith("#### "):
            _flush()
            current_role = "user"
            buf.append(line[5:].strip())
        elif line.startswith("> "):
            if current_role == "user":
                _flush()
                current_role = "assistant"
            buf.append(line[2:])
        else:
            if current_role == "user" and line.strip() == "":
                _flush()
                current_role = "assistant"
            elif not current_role and line.strip():
                current_role = "assistant"
                buf.append(line)
            else:
                buf.append(line)
    _flush()
    return turns


def parse_aider_history(path: Path) -> list[Session]:
    """Parse `.aider.chat.history.md` into one Session per `# aider chat started at ...` block."""
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    matches = list(_AIDER_SESSION_SPLIT_RE.finditer(raw))
    if not matches:
        return []

    sessions: list[Session] = []
    cwd = str(path.parent)
    project = path.parent.name or "aider"

    for idx, m in enumerate(matches):
        started = m.group(1).strip()
        start_pos = m.end()
        end_pos = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw)
        block = raw[start_pos:end_pos].strip()
        if not block:
            continue

        turns = _parse_aider_block(block, started)
        if not turns:
            continue

        safe_ts = re.sub(r"[^0-9A-Za-z]+", "-", started).strip("-") or str(idx)
        s = Session(
            id=f"aider:{project}-{safe_ts}",
            agent="aider",
            source_path=f"{path}#{idx}",
            project=project,
            cwd=cwd,
            started_at=started,
            updated_at=started,
            turns=turns,
        )
        sessions.append(finalize_session(s, path))

    return sessions


def parse_cline_task(task_dir: Path, *, agent_name: str = "cline") -> Session | None:
    """Parse a Cline / Roo Code / Kilo Code task directory (`api_conversation_history.json`)."""
    api_file = task_dir / "api_conversation_history.json"
    if not api_file.is_file():
        return None
    try:
        messages = json.loads(api_file.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(messages, list):
        return None

    turns: list[Turn] = []
    tool_calls_by_id: dict[str, ToolCall] = {}
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "")
        if role not in ("user", "assistant"):
            continue
        ts = normalize_timestamp(msg.get("ts") or msg.get("timestamp"))
        content = msg.get("content")
        texts: list[str] = []
        tcs: list[ToolCall] = []

        if isinstance(content, str):
            if content.strip():
                texts.append(content.strip())
        elif isinstance(content, list):
            for item in content:
                if not isinstance(item, dict):
                    continue
                itype = item.get("type")
                if itype == "text" and item.get("text"):
                    texts.append(str(item["text"]).strip())
                elif itype == "tool_use":
                    cid = str(item.get("id") or "")
                    tc = make_tool_call(
                        name=str(item.get("name") or "tool"),
                        raw_args=item.get("input"),
                        call_id=cid,
                    )
                    tcs.append(tc)
                    if cid:
                        tool_calls_by_id[cid] = tc
                elif itype == "tool_result":
                    cid = str(item.get("tool_use_id") or "")
                    out_raw = item.get("content")
                    out_str = out_raw if isinstance(out_raw, str) else json.dumps(out_raw, ensure_ascii=False)
                    if cid and cid in tool_calls_by_id:
                        tc = tool_calls_by_id[cid]
                        tc.output_preview = preview_text(out_str, 400)
                        tc.is_error = tc.is_error or bool(item.get("is_error")) or detect_error_output(out_str)

        if texts or tcs:
            turns.append(
                Turn(
                    index=0,
                    role=role,
                    timestamp=ts,
                    text="\n\n".join(texts),
                    tool_calls=tcs,
                )
            )

    if not turns:
        return None

    session = Session(
        id=f"{agent_name}:{task_dir.name}",
        agent=agent_name,
        source_path=str(api_file),
        turns=turns,
    )
    return finalize_session(session, api_file)


def parse_cursor_vscdb(db_path: Path, limit: int = 100) -> list[Session]:
    """Read Cursor Composer / Chat threads read-only from `state.vscdb`."""
    if not db_path.is_file():
        return []
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    except sqlite3.Error:
        return []

    sessions: list[Session] = []
    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        st = db_path.stat()

        # Newer Cursor builds store composer sessions in `cursorDiskKV` under `composerData:*`.
        if "cursorDiskKV" in tables:
            rows = conn.execute(
                "SELECT key, value FROM cursorDiskKV WHERE key LIKE 'composerData:%' LIMIT ?",
                (limit,),
            ).fetchall()
            for key, raw_val in rows:
                sess = _parse_cursor_composer_blob(str(key), raw_val, db_path, st)
                if sess is not None:
                    sessions.append(sess)

        # Workspace-level fallback in `ItemTable` under `aiService.prompts` / `workbench.panel.aichat.view.aichat.chatdata`.
        if not sessions and "ItemTable" in tables:
            row = conn.execute(
                "SELECT value FROM ItemTable WHERE key = 'workbench.panel.aichat.view.aichat.chatdata'"
            ).fetchone()
            if row and row[0]:
                try:
                    data = json.loads(row[0])
                except json.JSONDecodeError:
                    data = {}
                for tab in (data.get("tabs") or [])[:limit]:
                    if not isinstance(tab, dict):
                        continue
                    turns: list[Turn] = []
                    for bubble in tab.get("bubbles") or []:
                        if not isinstance(bubble, dict):
                            continue
                        btype = str(bubble.get("type") or "")
                        role = "user" if btype == "user" else "assistant"
                        text = str(bubble.get("text") or bubble.get("rawText") or "").strip()
                        if text:
                            turns.append(
                                Turn(
                                    index=0,
                                    role=role,
                                    timestamp=normalize_timestamp(bubble.get("timestamp")),
                                    text=text,
                                    model=str(bubble.get("modelType") or ""),
                                )
                            )
                    if not turns:
                        continue
                    tid = str(tab.get("tabId") or tab.get("id") or len(sessions))
                    s = Session(
                        id=f"cursor:{tid}",
                        agent="cursor",
                        source_path=f"{db_path}#{tid}",
                        title=str(tab.get("chatTitle") or ""),
                        file_mtime=st.st_mtime,
                        file_size=st.st_size,
                        turns=turns,
                    )
                    sessions.append(finalize_session(s))
    finally:
        conn.close()

    return sessions


def _parse_cursor_composer_blob(
    key: str, raw_val: Any, db_path: Path, st: Any
) -> Session | None:
    if not raw_val:
        return None
    try:
        doc = json.loads(raw_val if isinstance(raw_val, str) else raw_val.decode("utf-8", errors="replace"))
    except (json.JSONDecodeError, AttributeError):
        return None
    if not isinstance(doc, dict):
        return None

    turns: list[Turn] = []
    for msg in doc.get("conversation") or []:
        if not isinstance(msg, dict):
            continue
        mtype = msg.get("type")
        role = "user" if mtype in (1, "user") else "assistant"
        text = str(msg.get("text") or "").strip()
        if text:
            turns.append(
                Turn(
                    index=0,
                    role=role,
                    timestamp=normalize_timestamp(msg.get("timestamp") or msg.get("createdAt")),
                    text=text,
                    model=str(msg.get("modelName") or ""),
                )
            )
    if not turns:
        return None

    cid = str(doc.get("composerId") or key.split(":", 1)[-1])
    s = Session(
        id=f"cursor:{cid}",
        agent="cursor",
        source_path=f"{db_path}#{cid}",
        title=str(doc.get("name") or ""),
        started_at=normalize_timestamp(doc.get("createdAt")),
        updated_at=normalize_timestamp(doc.get("lastUpdatedAt")),
        file_mtime=st.st_mtime,
        file_size=st.st_size,
        turns=turns,
    )
    return finalize_session(s)


def parse_copilot_session(path: Path) -> Session | None:
    """Parse GitHub Copilot Chat (VS Code chatSessions/*.json) or Copilot CLI (*.jsonl) sessions."""
    if not path.is_file():
        return None
    try:
        raw = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None
    if not raw:
        return None

    turns: list[Turn] = []
    title = ""
    session_id = path.stem
    started_at = ""
    updated_at = ""

    if path.suffix.lower() == ".jsonl":
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(ev, dict):
                continue
            ts = normalize_timestamp(ev.get("timestamp"))
            ev_type = str(ev.get("type") or "")
            data = ev.get("data") if isinstance(ev.get("data"), dict) else ev
            if ev_type in ("user.message", "user") or data.get("role") == "user":
                txt = str(data.get("content") or data.get("text") or "").strip()
                if txt:
                    turns.append(Turn(index=0, role="user", timestamp=ts, text=txt))
            elif ev_type in ("assistant.message", "assistant") or data.get("role") == "assistant":
                txt = str(data.get("content") or data.get("text") or "").strip()
                tcs: list[ToolCall] = []
                for req in data.get("toolRequests") or data.get("tool_calls") or []:
                    if isinstance(req, dict):
                        tcs.append(
                            make_tool_call(
                                str(req.get("name") or "tool"),
                                req.get("arguments") or req.get("input"),
                                call_id=str(req.get("toolCallId") or req.get("id") or ""),
                            )
                        )
                if txt or tcs:
                    turns.append(
                        Turn(
                            index=0,
                            role="assistant",
                            timestamp=ts,
                            text=txt,
                            tool_calls=tcs,
                            model=str(data.get("model") or ""),
                        )
                    )
    else:
        try:
            doc = json.loads(raw)
        except json.JSONDecodeError:
            return None
        if not isinstance(doc, dict):
            return None
        session_id = str(doc.get("sessionId") or path.stem)
        title = str(doc.get("customTitle") or doc.get("title") or "")
        started_at = normalize_timestamp(doc.get("creationDate"))
        updated_at = normalize_timestamp(doc.get("lastMessageDate"))
        for req in doc.get("requests") or []:
            if not isinstance(req, dict):
                continue
            ts = normalize_timestamp(req.get("timestamp"))
            msg = req.get("message")
            user_txt = (
                str(msg.get("text") or "").strip()
                if isinstance(msg, dict)
                else str(msg or "").strip()
            )
            if user_txt:
                turns.append(Turn(index=0, role="user", timestamp=ts, text=user_txt))
            resp_parts: list[str] = []
            tcs: list[ToolCall] = []
            for part in req.get("response") or []:
                if isinstance(part, dict):
                    kind = str(part.get("kind") or "")
                    if kind == "toolInvocationSerialized":
                        tcs.append(
                            make_tool_call(
                                str(part.get("toolId") or part.get("invocationMessage") or "tool"),
                                part.get("toolSpecificData") or part.get("pastTenseMessage"),
                            )
                        )
                    elif isinstance(part.get("value"), str) and part["value"].strip():
                        resp_parts.append(part["value"].strip())
                elif isinstance(part, str) and part.strip():
                    resp_parts.append(part.strip())
            if resp_parts or tcs:
                turns.append(
                    Turn(
                        index=0,
                        role="assistant",
                        timestamp=ts,
                        text="\n".join(resp_parts),
                        tool_calls=tcs,
                        model=str(req.get("modelId") or ""),
                    )
                )

    if not turns:
        return None
    s = Session(
        id=f"copilot:{session_id}",
        agent="copilot",
        source_path=str(path),
        title=title,
        started_at=started_at,
        updated_at=updated_at,
        turns=turns,
    )
    return finalize_session(s, path)


def parse_continue_session(path: Path) -> Session | None:
    """Parse Continue.dev local JSON session (`~/.continue/sessions/*.json`)."""
    if not path.is_file():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(doc, dict):
        return None

    turns: list[Turn] = []
    for item in doc.get("history") or []:
        if not isinstance(item, dict):
            continue
        msg = item.get("message") if isinstance(item.get("message"), dict) else item
        role = str(msg.get("role") or "")
        if role not in ("user", "assistant"):
            continue
        content = msg.get("content")
        if isinstance(content, list):
            parts = [
                str(p.get("text") or "")
                for p in content
                if isinstance(p, dict) and p.get("type") == "text"
            ]
            txt = "\n".join(p for p in parts if p).strip()
        else:
            txt = str(content or "").strip()
        if txt:
            turns.append(Turn(index=0, role=role, text=txt))

    if not turns:
        return None
    sid = str(doc.get("sessionId") or path.stem)
    cwd = str(doc.get("workspaceDirectory") or "")
    s = Session(
        id=f"continue:{sid}",
        agent="continue",
        source_path=str(path),
        title=str(doc.get("title") or ""),
        cwd=cwd,
        turns=turns,
    )
    return finalize_session(s, path)
