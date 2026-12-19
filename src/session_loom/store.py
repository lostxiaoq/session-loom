"""Incremental SQLite + FTS5 (with CJK/substring fallback) session index."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import Session, TokenUsage, ToolCall, Turn
from .parsers import discover_sources, parse_source

_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")
_FTS_TOKEN_RE = re.compile(r"[A-Za-z0-9_./:-]+")
_TAG_CLEAN_RE = re.compile(r"[^\w.\-\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]+")


def normalize_tags(tags: list[str] | tuple[str, ...] | set[str] | None) -> list[str]:
    """Normalize tags: strip leading '#', lowercase, remove unsafe punctuation, deduplicate."""
    if not tags:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw in tags:
        cleaned = _TAG_CLEAN_RE.sub("-", str(raw or "").strip().lstrip("#").lower()).strip("-")
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        out.append(cleaned[:32])
        if len(out) >= 20:
            break
    return out


def _parse_since_cutoff(since: str | None) -> str | None:
    if not since:
        return None
    raw = since.strip()
    if not raw:
        return None
    low = raw.lower()
    m_rel = re.fullmatch(r"(\d+)([hdw])", low)
    if m_rel:
        n = int(m_rel.group(1))
        unit = m_rel.group(2)
        delta = (
            dt.timedelta(hours=n)
            if unit == "h"
            else dt.timedelta(days=n)
            if unit == "d"
            else dt.timedelta(weeks=n)
        )
        return (dt.datetime.now(dt.timezone.utc) - delta).strftime("%Y-%m-%dT%H:%M:%SZ")
    if len(raw) > 10 and ("T" in raw or "t" in raw):
        return raw.upper()
    return raw[:10]


def default_db_path() -> Path:
    env = os.environ.get("SESSION_LOOM_DB")
    if env:
        return Path(env).expanduser()
    xdg = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg).expanduser() if xdg else Path(os.path.expanduser("~")) / ".cache"
    return base / "session-loom" / "index.db"


@dataclass(slots=True)
class SyncReport:
    scanned_sources: int = 0
    indexed_sessions: int = 0
    skipped_unchanged: int = 0
    total_sessions: int = 0


@dataclass(slots=True)
class SearchHit:
    session_id: str
    agent: str
    title: str
    project: str
    model: str
    updated_at: str
    turn_index: int
    role: str
    snippet: str
    score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "agent": self.agent,
            "title": self.title,
            "project": self.project,
            "model": self.model,
            "updated_at": self.updated_at,
            "turn_index": self.turn_index,
            "role": self.role,
            "snippet": self.snippet,
            "score": round(self.score, 4),
        }


class SessionStore:
    """Local SQLite store with FTS5 full-text search across all indexed sessions."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def compact(self) -> dict[str, int]:
        """Run SQLite optimize, WAL truncate checkpoint & VACUUM to reclaim unused space."""
        before = self.db_path.stat().st_size if self.db_path.exists() else 0
        self._conn.commit()
        self._conn.execute("PRAGMA optimize")
        self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self._conn.execute("VACUUM")
        after = self.db_path.stat().st_size if self.db_path.exists() else 0
        return {
            "before_bytes": before,
            "after_bytes": after,
            "reclaimed_bytes": max(0, before - after),
        }

    def __enter__(self) -> SessionStore:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            PRAGMA journal_mode = WAL;
            PRAGMA synchronous = NORMAL;

            CREATE TABLE IF NOT EXISTS source_fingerprints (
                source_path TEXT PRIMARY KEY,
                agent TEXT NOT NULL,
                file_mtime REAL NOT NULL,
                file_size INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                agent TEXT NOT NULL,
                source_path TEXT NOT NULL,
                title TEXT NOT NULL,
                project TEXT NOT NULL,
                cwd TEXT NOT NULL,
                git_branch TEXT NOT NULL,
                model TEXT NOT NULL,
                started_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                file_mtime REAL NOT NULL,
                file_size INTEGER NOT NULL,
                turn_count INTEGER NOT NULL,
                tool_call_count INTEGER NOT NULL,
                error_count INTEGER NOT NULL,
                input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,
                cache_read_tokens INTEGER NOT NULL,
                cache_write_tokens INTEGER NOT NULL,
                reasoning_tokens INTEGER NOT NULL,
                estimated_cost_usd REAL NOT NULL,
                files_read_json TEXT NOT NULL,
                files_edited_json TEXT NOT NULL,
                commands_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS turns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                turn_index INTEGER NOT NULL,
                role TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                text TEXT NOT NULL,
                thinking TEXT NOT NULL,
                model TEXT NOT NULL,
                input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,
                cache_read_tokens INTEGER NOT NULL,
                cache_write_tokens INTEGER NOT NULL,
                reasoning_tokens INTEGER NOT NULL,
                tool_calls_json TEXT NOT NULL,
                searchable TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS session_annotations (
                session_id TEXT PRIMARY KEY,
                pinned INTEGER NOT NULL DEFAULT 0,
                tags_json TEXT NOT NULL DEFAULT '[]',
                note TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_updated ON sessions(updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_sessions_agent ON sessions(agent);
            CREATE INDEX IF NOT EXISTS idx_sessions_project ON sessions(project);
            CREATE INDEX IF NOT EXISTS idx_turns_session ON turns(session_id, turn_index);
            CREATE INDEX IF NOT EXISTS idx_annotations_pinned ON session_annotations(pinned DESC);

            CREATE VIRTUAL TABLE IF NOT EXISTS turns_fts USING fts5(
                session_id UNINDEXED,
                turn_index UNINDEXED,
                role UNINDEXED,
                searchable,
                tokenize = 'unicode61 remove_diacritics 2'
            );
            """
        )
        self._conn.commit()

    def upsert_session(self, session: Session) -> None:
        cur = self._conn.cursor()
        cur.execute("DELETE FROM turns WHERE session_id = ?", (session.id,))
        cur.execute("DELETE FROM turns_fts WHERE session_id = ?", (session.id,))
        cur.execute(
            """
            INSERT INTO sessions (
                id, agent, source_path, title, project, cwd, git_branch, model,
                started_at, updated_at, file_mtime, file_size,
                turn_count, tool_call_count, error_count,
                input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, reasoning_tokens,
                estimated_cost_usd, files_read_json, files_edited_json, commands_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                agent=excluded.agent,
                source_path=excluded.source_path,
                title=excluded.title,
                project=excluded.project,
                cwd=excluded.cwd,
                git_branch=excluded.git_branch,
                model=excluded.model,
                started_at=excluded.started_at,
                updated_at=excluded.updated_at,
                file_mtime=excluded.file_mtime,
                file_size=excluded.file_size,
                turn_count=excluded.turn_count,
                tool_call_count=excluded.tool_call_count,
                error_count=excluded.error_count,
                input_tokens=excluded.input_tokens,
                output_tokens=excluded.output_tokens,
                cache_read_tokens=excluded.cache_read_tokens,
                cache_write_tokens=excluded.cache_write_tokens,
                reasoning_tokens=excluded.reasoning_tokens,
                estimated_cost_usd=excluded.estimated_cost_usd,
                files_read_json=excluded.files_read_json,
                files_edited_json=excluded.files_edited_json,
                commands_json=excluded.commands_json
            """,
            (
                session.id,
                session.agent,
                session.source_path,
                session.title,
                session.project,
                session.cwd,
                session.git_branch,
                session.model,
                session.started_at,
                session.updated_at,
                session.file_mtime,
                session.file_size,
                session.turn_count,
                session.tool_call_count,
                session.error_count,
                session.usage.input_tokens,
                session.usage.output_tokens,
                session.usage.cache_read_tokens,
                session.usage.cache_write_tokens,
                session.usage.reasoning_tokens,
                session.estimated_cost_usd,
                json.dumps(session.files_read, ensure_ascii=False),
                json.dumps(session.files_edited, ensure_ascii=False),
                json.dumps(session.commands_run, ensure_ascii=False),
            ),
        )

        turn_rows: list[tuple[Any, ...]] = []
        fts_rows: list[tuple[Any, ...]] = []
        for t in session.turns:
            tc_blob = json.dumps([tc.to_dict() for tc in t.tool_calls], ensure_ascii=False)
            tc_text = " ".join(
                f"{tc.name} {tc.file_path} {tc.command} {tc.arguments_preview} {tc.output_preview}"
                for tc in t.tool_calls
            )
            searchable = "\n".join(p for p in (t.text, tc_text) if p).strip()
            turn_rows.append(
                (
                    session.id,
                    t.index,
                    t.role,
                    t.timestamp,
                    t.text,
                    t.thinking,
                    t.model,
                    t.usage.input_tokens,
                    t.usage.output_tokens,
                    t.usage.cache_read_tokens,
                    t.usage.cache_write_tokens,
                    t.usage.reasoning_tokens,
                    tc_blob,
                    searchable,
                )
            )
            if searchable:
                fts_rows.append((session.id, t.index, t.role, searchable))

        if turn_rows:
            cur.executemany(
                """
                INSERT INTO turns (
                    session_id, turn_index, role, timestamp, text, thinking, model,
                    input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, reasoning_tokens,
                    tool_calls_json, searchable
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                turn_rows,
            )
        if fts_rows:
            cur.executemany(
                "INSERT INTO turns_fts (session_id, turn_index, role, searchable) VALUES (?, ?, ?, ?)",
                fts_rows,
            )

    def sync(
        self,
        *,
        agents: set[str] | None = None,
        roots: dict[str, Path] | None = None,
        home: Path | None = None,
        force: bool = False,
    ) -> SyncReport:
        """Incrementally discover and index all modified or new local agent sessions."""
        report = SyncReport()
        existing = {
            r["source_path"]: (r["file_mtime"], r["file_size"])
            for r in self._conn.execute(
                "SELECT source_path, file_mtime, file_size FROM source_fingerprints"
            ).fetchall()
        }

        for src in discover_sources(agents=agents, roots=roots, home=home):
            report.scanned_sources += 1
            try:
                st = src.path.stat()
            except OSError:
                continue
            key = str(src.path)
            prev = existing.get(key)
            if not force and prev is not None and prev[0] == st.st_mtime and prev[1] == st.st_size:
                report.skipped_unchanged += 1
                continue

            sessions = parse_source(src)
            for s in sessions:
                self.upsert_session(s)
                report.indexed_sessions += 1

            self._conn.execute(
                """
                INSERT INTO source_fingerprints (source_path, agent, file_mtime, file_size)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(source_path) DO UPDATE SET
                    agent=excluded.agent,
                    file_mtime=excluded.file_mtime,
                    file_size=excluded.file_size
                """,
                (key, src.agent, st.st_mtime, st.st_size),
            )

        self._conn.commit()
        report.total_sessions = int(
            self._conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        )
        return report

    def list_sessions(
        self,
        *,
        agent: str | None = None,
        project: str | None = None,
        query: str | None = None,
        sort_by: str = "recent",
        since: str | None = None,
        has_errors: bool = False,
        pinned_only: bool = False,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if agent:
            clauses.append("s.agent = ?")
            params.append(agent)
        if project:
            clauses.append("LOWER(s.project) LIKE ?")
            params.append(f"%{project.lower()}%")
        if query:
            like = f"%{query.lower()}%"
            clauses.append(
                "(LOWER(s.title) LIKE ? OR LOWER(s.project) LIKE ? OR LOWER(s.cwd) LIKE ? OR LOWER(s.id) LIKE ? OR LOWER(COALESCE(a.note, '')) LIKE ?)"
            )
            params.extend([like, like, like, like, like])
        cutoff = _parse_since_cutoff(since)
        if cutoff:
            clauses.append("s.updated_at >= ?")
            params.append(cutoff)
        if has_errors:
            clauses.append("s.error_count > 0")
        if pinned_only:
            clauses.append("COALESCE(a.pinned, 0) = 1")
        if tag:
            norm_list = normalize_tags([tag])
            if norm_list:
                clauses.append("COALESCE(a.tags_json, '[]') LIKE ?")
                params.append(f'%"{norm_list[0]}"%')

        order_map = {
            "recent": "COALESCE(a.pinned, 0) DESC, s.updated_at DESC, s.id DESC",
            "cost": "s.estimated_cost_usd DESC, s.updated_at DESC",
            "tokens": "(s.input_tokens + s.output_tokens + s.cache_read_tokens + s.cache_write_tokens + s.reasoning_tokens) DESC, s.updated_at DESC",
            "errors": "s.error_count DESC, s.updated_at DESC",
        }
        order_sql = order_map.get(sort_by, order_map["recent"])

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT
                s.*,
                COALESCE(a.pinned, 0) AS pinned,
                COALESCE(a.tags_json, '[]') AS tags_json,
                COALESCE(a.note, '') AS note
            FROM sessions s
            LEFT JOIN session_annotations a ON a.session_id = s.id
            {where}
            ORDER BY {order_sql}
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        return [self._row_to_summary(r) for r in self._conn.execute(sql, params).fetchall()]

    def resolve_session_id(self, session_id: str) -> str | None:
        row = self._conn.execute(
            "SELECT id FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if row is None:
            row = self._conn.execute(
                "SELECT id FROM sessions WHERE id LIKE ? OR id LIKE ? ORDER BY updated_at DESC LIMIT 1",
                (f"{session_id}%", f"%:{session_id}%"),
            ).fetchone()
        return str(row["id"]) if row is not None else None

    def get_annotation(self, session_id: str) -> dict[str, Any]:
        sid = self.resolve_session_id(session_id) or session_id
        row = self._conn.execute(
            "SELECT pinned, tags_json, note FROM session_annotations WHERE session_id = ?",
            (sid,),
        ).fetchone()
        if row is None:
            return {"session_id": sid, "pinned": False, "tags": [], "note": ""}
        return {
            "session_id": sid,
            "pinned": bool(row["pinned"]),
            "tags": json.loads(row["tags_json"] or "[]"),
            "note": str(row["note"] or ""),
        }

    def set_annotation(
        self,
        session_id: str,
        *,
        pinned: bool | None = None,
        tags: list[str] | None = None,
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        sid = self.resolve_session_id(session_id)
        if sid is None:
            raise KeyError(f"Session not found: {session_id}")
        cur_ann = self.get_annotation(sid)
        new_pinned = cur_ann["pinned"] if pinned is None else bool(pinned)
        if tags is not None:
            new_tags = normalize_tags(tags)
        else:
            merged = list(cur_ann["tags"])
            if add_tags:
                merged.extend(add_tags)
            new_tags = normalize_tags(merged)
            if remove_tags:
                rm = set(normalize_tags(remove_tags))
                new_tags = [t for t in new_tags if t not in rm]
        new_note = cur_ann["note"] if note is None else str(note).strip()[:1000]

        if not new_pinned and not new_tags and not new_note:
            self._conn.execute("DELETE FROM session_annotations WHERE session_id = ?", (sid,))
        else:
            now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            self._conn.execute(
                """
                INSERT INTO session_annotations (session_id, pinned, tags_json, note, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    pinned=excluded.pinned,
                    tags_json=excluded.tags_json,
                    note=excluded.note,
                    updated_at=excluded.updated_at
                """,
                (sid, 1 if new_pinned else 0, json.dumps(new_tags, ensure_ascii=False), new_note, now_iso),
            )
        self._conn.commit()
        return {"session_id": sid, "pinned": new_pinned, "tags": new_tags, "note": new_note}

    def list_tags(self) -> list[dict[str, Any]]:
        counts: dict[str, int] = {}
        rows = self._conn.execute(
            """
            SELECT a.tags_json
            FROM session_annotations a
            JOIN sessions s ON s.id = a.session_id
            """
        ).fetchall()
        for r in rows:
            for t in json.loads(r["tags_json"] or "[]"):
                counts[t] = counts.get(t, 0) + 1
        return [
            {"tag": tag, "count": cnt}
            for tag, cnt in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        ]

    def get_session(self, session_id: str) -> Session | None:
        row = self._conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if row is None:
            # Allow convenient short prefix lookup (e.g. `claude:3ab7` or bare UUID prefix)
            row = self._conn.execute(
                "SELECT * FROM sessions WHERE id LIKE ? OR id LIKE ? ORDER BY updated_at DESC LIMIT 1",
                (f"{session_id}%", f"%:{session_id}%"),
            ).fetchone()
        if row is None:
            return None

        sid = row["id"]
        turn_rows = self._conn.execute(
            "SELECT * FROM turns WHERE session_id = ? ORDER BY turn_index ASC",
            (sid,),
        ).fetchall()
        turns: list[Turn] = []
        for tr in turn_rows:
            tcs_raw = json.loads(tr["tool_calls_json"] or "[]")
            tcs = [ToolCall(**tc) for tc in tcs_raw if isinstance(tc, dict)]
            turns.append(
                Turn(
                    index=tr["turn_index"],
                    role=tr["role"],
                    timestamp=tr["timestamp"],
                    text=tr["text"],
                    thinking=tr["thinking"],
                    model=tr["model"],
                    usage=TokenUsage(
                        input_tokens=tr["input_tokens"],
                        output_tokens=tr["output_tokens"],
                        cache_read_tokens=tr["cache_read_tokens"],
                        cache_write_tokens=tr["cache_write_tokens"],
                        reasoning_tokens=tr["reasoning_tokens"],
                    ),
                    tool_calls=tcs,
                )
            )

        return Session(
            id=sid,
            agent=row["agent"],
            source_path=row["source_path"],
            title=row["title"],
            project=row["project"],
            cwd=row["cwd"],
            git_branch=row["git_branch"],
            model=row["model"],
            started_at=row["started_at"],
            updated_at=row["updated_at"],
            file_mtime=row["file_mtime"],
            file_size=row["file_size"],
            turns=turns,
            usage=TokenUsage(
                input_tokens=row["input_tokens"],
                output_tokens=row["output_tokens"],
                cache_read_tokens=row["cache_read_tokens"],
                cache_write_tokens=row["cache_write_tokens"],
                reasoning_tokens=row["reasoning_tokens"],
            ),
            files_read=json.loads(row["files_read_json"] or "[]"),
            files_edited=json.loads(row["files_edited_json"] or "[]"),
            commands_run=json.loads(row["commands_json"] or "[]"),
            estimated_cost_usd=row["estimated_cost_usd"],
        )

    def search(
        self,
        query: str,
        *,
        agent: str | None = None,
        project: str | None = None,
        since: str | None = None,
        role: str | None = None,
        regex: bool = False,
        limit: int = 25,
    ) -> list[SearchHit]:
        """Full-text search using FTS5 with CJK/substring fallback and optional regex/role filters."""
        q = (query or "").strip()
        if not q:
            return []

        cutoff = _parse_since_cutoff(since)
        role_norm = (role or "").strip().lower() or None

        if regex:
            return self._search_regex(
                q, agent=agent, project=project, cutoff=cutoff, role=role_norm, limit=limit
            )

        use_substring = bool(_CJK_RE.search(q))
        hits: list[SearchHit] = []

        if not use_substring:
            fts_query = _build_fts_query(q)
            if fts_query:
                hits = self._search_fts(
                    fts_query,
                    agent=agent,
                    project=project,
                    cutoff=cutoff,
                    role=role_norm,
                    limit=limit,
                )

        if not hits:
            hits = self._search_like(
                q, agent=agent, project=project, cutoff=cutoff, role=role_norm, limit=limit
            )

        return hits

    def _search_fts(
        self,
        fts_query: str,
        *,
        agent: str | None,
        project: str | None,
        cutoff: str | None,
        role: str | None = None,
        limit: int,
    ) -> list[SearchHit]:
        clauses = ["turns_fts MATCH ?"]
        params: list[Any] = [fts_query]
        if agent:
            clauses.append("s.agent = ?")
            params.append(agent)
        if project:
            clauses.append("LOWER(s.project) LIKE ?")
            params.append(f"%{project.lower()}%")
        if cutoff:
            clauses.append("s.updated_at >= ?")
            params.append(cutoff)
        if role:
            clauses.append("turns_fts.role = ?")
            params.append(role)

        sql = f"""
            SELECT
                s.id AS session_id,
                s.agent,
                s.title,
                s.project,
                s.model,
                s.updated_at,
                turns_fts.turn_index,
                turns_fts.role,
                snippet(turns_fts, 3, '[[', ']]', ' … ', 28) AS snippet,
                bm25(turns_fts) AS rank
            FROM turns_fts
            JOIN sessions s ON s.id = turns_fts.session_id
            WHERE {' AND '.join(clauses)}
            ORDER BY rank ASC, s.updated_at DESC
            LIMIT ?
        """
        params.append(limit)
        try:
            rows = self._conn.execute(sql, params).fetchall()
        except sqlite3.OperationalError:
            return []

        return [
            SearchHit(
                session_id=r["session_id"],
                agent=r["agent"],
                title=r["title"],
                project=r["project"],
                model=r["model"],
                updated_at=r["updated_at"],
                turn_index=int(r["turn_index"]),
                role=r["role"],
                snippet=r["snippet"] or "",
                score=abs(float(r["rank"] or 0.0)),
            )
            for r in rows
        ]

    def _search_like(
        self,
        query: str,
        *,
        agent: str | None,
        project: str | None,
        cutoff: str | None,
        role: str | None = None,
        limit: int,
    ) -> list[SearchHit]:
        terms = [t for t in re.split(r"\s+", query.strip()) if t]
        clauses: list[str] = []
        params: list[Any] = []
        for term in terms:
            clauses.append("LOWER(t.searchable) LIKE ?")
            params.append(f"%{term.lower()}%")
        if agent:
            clauses.append("s.agent = ?")
            params.append(agent)
        if project:
            clauses.append("LOWER(s.project) LIKE ?")
            params.append(f"%{project.lower()}%")
        if cutoff:
            clauses.append("s.updated_at >= ?")
            params.append(cutoff)
        if role:
            clauses.append("t.role = ?")
            params.append(role)

        sql = f"""
            SELECT
                s.id AS session_id,
                s.agent,
                s.title,
                s.project,
                s.model,
                s.updated_at,
                t.turn_index,
                t.role,
                t.searchable
            FROM turns t
            JOIN sessions s ON s.id = t.session_id
            WHERE {' AND '.join(clauses)}
            ORDER BY s.updated_at DESC, t.turn_index ASC
            LIMIT ?
        """
        params.append(limit)
        rows = self._conn.execute(sql, params).fetchall()
        return [
            SearchHit(
                session_id=r["session_id"],
                agent=r["agent"],
                title=r["title"],
                project=r["project"],
                model=r["model"],
                updated_at=r["updated_at"],
                turn_index=int(r["turn_index"]),
                role=r["role"],
                snippet=_extract_like_snippet(r["searchable"], terms[0]),
                score=1.0,
            )
            for r in rows
        ]

    def _search_regex(
        self,
        pattern: str,
        *,
        agent: str | None,
        project: str | None,
        cutoff: str | None,
        role: str | None = None,
        limit: int,
    ) -> list[SearchHit]:
        try:
            compiled = re.compile(pattern, re.IGNORECASE)
        except re.error as exc:
            raise ValueError(f"Invalid regular expression: {exc}") from exc

        clauses: list[str] = ["t.searchable != ''"]
        params: list[Any] = []
        if agent:
            clauses.append("s.agent = ?")
            params.append(agent)
        if project:
            clauses.append("LOWER(s.project) LIKE ?")
            params.append(f"%{project.lower()}%")
        if cutoff:
            clauses.append("s.updated_at >= ?")
            params.append(cutoff)
        if role:
            clauses.append("t.role = ?")
            params.append(role)

        sql = f"""
            SELECT
                s.id AS session_id,
                s.agent,
                s.title,
                s.project,
                s.model,
                s.updated_at,
                t.turn_index,
                t.role,
                t.searchable
            FROM turns t
            JOIN sessions s ON s.id = t.session_id
            WHERE {' AND '.join(clauses)}
            ORDER BY s.updated_at DESC, t.turn_index ASC
        """
        cur = self._conn.execute(sql, params)
        hits: list[SearchHit] = []
        target = max(1, limit)
        for r in cur:
            blob = str(r["searchable"] or "")
            m = compiled.search(blob)
            if not m:
                continue
            start = max(0, m.start() - 70)
            end = min(len(blob), m.end() + 90)
            prefix = "… " if start > 0 else ""
            suffix = " …" if end < len(blob) else ""
            snip = f"{prefix}{blob[start:m.start()]}[[{blob[m.start():m.end()]}]]{blob[m.end():end]}{suffix}"
            snip = re.sub(r"\s+", " ", snip).strip()
            hits.append(
                SearchHit(
                    session_id=r["session_id"],
                    agent=r["agent"],
                    title=r["title"],
                    project=r["project"],
                    model=r["model"],
                    updated_at=r["updated_at"],
                    turn_index=int(r["turn_index"]),
                    role=r["role"],
                    snippet=snip,
                    score=1.0,
                )
            )
            if len(hits) >= target:
                break
        return hits

    def _row_to_summary(self, r: sqlite3.Row) -> dict[str, Any]:
        usage = TokenUsage(
            input_tokens=r["input_tokens"],
            output_tokens=r["output_tokens"],
            cache_read_tokens=r["cache_read_tokens"],
            cache_write_tokens=r["cache_write_tokens"],
            reasoning_tokens=r["reasoning_tokens"],
        )
        cols = set(r.keys())
        return {
            "id": r["id"],
            "agent": r["agent"],
            "title": r["title"],
            "project": r["project"],
            "cwd": r["cwd"],
            "git_branch": r["git_branch"],
            "model": r["model"],
            "started_at": r["started_at"],
            "updated_at": r["updated_at"],
            "turn_count": r["turn_count"],
            "tool_call_count": r["tool_call_count"],
            "error_count": r["error_count"],
            "usage": usage.to_dict(),
            "estimated_cost_usd": round(float(r["estimated_cost_usd"]), 4),
            "files_edited": json.loads(r["files_edited_json"] or "[]")[:20],
            "files_read": json.loads(r["files_read_json"] or "[]")[:20],
            "source_path": r["source_path"],
            "pinned": bool(r["pinned"]) if "pinned" in cols else False,
            "tags": json.loads(r["tags_json"] or "[]") if "tags_json" in cols else [],
            "note": str(r["note"] or "") if "note" in cols else "",
        }


def _build_fts_query(raw: str) -> str:
    tokens = _FTS_TOKEN_RE.findall(raw)
    if not tokens:
        return ""
    return " AND ".join(f'"{t.replace(chr(34), "")}"' for t in tokens[:10])


def _extract_like_snippet(text: str, needle: str, radius: int = 90) -> str:
    if not text:
        return ""
    low = text.lower()
    idx = low.find(needle.lower())
    if idx < 0:
        return text[: radius * 2]
    start = max(0, idx - radius)
    end = min(len(text), idx + len(needle) + radius)
    piece = text[start:end].replace("\n", " ")
    prefix = "… " if start > 0 else ""
    suffix = " …" if end < len(text) else ""
    # Highlight first match with [[...]] matching FTS5 marker
    rel = idx - start
    highlighted = (
        piece[:rel] + "[[" + piece[rel : rel + len(needle)] + "]]" + piece[rel + len(needle) :]
    )
    return f"{prefix}{highlighted}{suffix}"
