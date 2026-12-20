"""Local HTTP server backing `session-loom ui` (strictly localhost by default)."""

from __future__ import annotations

import datetime as dt
import json
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .analytics import compute_analytics, compute_waste_leaderboard, export_sessions_csv
from .archive import archive_sessions, audit_claude_retention
from .audit import audit_secrets
from .card import generate_card_svg
from .commands import extract_commands
from .compare import compare_sessions
from .diagnostics import diagnose_session
from .digest import build_digest, format_digest
from .distill import blame_file, distill_project_memory
from .doctor import run_doctor
from .exporter import export_json, export_markdown, export_standalone_html, redact_session_payload
from .handoff import generate_handoff
from .pr_notes import generate_pr_notes
from .pricing import estimate_cache_savings_usd
from .projects import list_project_portfolio
from .prompts import extract_prompts
from .redactor import redact_str
from .report import build_report_data, render_report_html, render_report_markdown
from .store import SessionStore
from .tools_telemetry import compute_tool_telemetry
from .ui_template import render_app_html
from .whatif import simulate_model_costs


def make_handler(store: SessionStore) -> type[BaseHTTPRequestHandler]:
    app_html = render_app_html().encode("utf-8")

    class LoomHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, payload: Any, status: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_html(self, raw: bytes, *, filename: str | None = None) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path in ("/", "/index.html"):
                self._send_html(app_html)
                return

            if path == "/api/stats":
                agent = (qs.get("agent") or [None])[0]
                since = (qs.get("since") or [None])[0]
                self._send_json(compute_analytics(store, agent=agent, since=since))
                return

            if path == "/api/stats.csv":
                agent = (qs.get("agent") or [None])[0]
                since = (qs.get("since") or [None])[0]
                csv_bytes = export_sessions_csv(store, agent=agent, since=since).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="session-loom-spend.csv"')
                self.send_header("Content-Length", str(len(csv_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(csv_bytes)
                return

            if path == "/api/waste":
                agent = (qs.get("agent") or [None])[0]
                since = (qs.get("since") or [None])[0]
                limit = int((qs.get("limit") or ["8"])[0])
                self._send_json(
                    compute_waste_leaderboard(store, agent=agent, since=since, limit=min(limit, 50))
                )
                return

            if path == "/api/guard":
                self._send_json(audit_claude_retention(store).to_dict())
                return

            if path == "/api/audit":
                agent = (qs.get("agent") or [None])[0]
                project = (qs.get("project") or [None])[0]
                since = (qs.get("since") or [None])[0]
                limit = int((qs.get("limit") or ["50"])[0])
                self._send_json(
                    audit_secrets(
                        store,
                        agent=agent,
                        project=project,
                        since=since,
                        limit=min(limit, 200),
                    )
                )
                return

            if path == "/api/doctor":
                self._send_json(run_doctor(store))
                return

            if path == "/api/digest":
                days_raw = (qs.get("days") or ["7"])[0]
                days = int(days_raw) if days_raw.isdigit() else 7
                proj = (qs.get("project") or [None])[0]
                fmt = (qs.get("format") or ["markdown"])[0]
                today_raw = (qs.get("today") or [None])[0]
                today_val = None
                if today_raw:
                    try:
                        today_val = dt.date.fromisoformat(today_raw[:10])
                    except ValueError:
                        today_val = None
                dig = build_digest(store, days=days, project=proj, today=today_val)
                self._send_json({**dig, "formatted": format_digest(dig, fmt=fmt)})
                return

            if path == "/api/card.svg":
                theme = (qs.get("theme") or ["dark"])[0]
                title = (qs.get("title") or ["AI Coding Footprint"])[0]
                days_raw = (qs.get("days") or [""])[0]
                days = int(days_raw) if days_raw.isdigit() else None
                svg = generate_card_svg(store, days=days, theme=theme, title=title)
                data = svg.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
                self.send_header("Content-Disposition", 'inline; filename="ai-coding-card.svg"')
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

            if path == "/api/blame":
                fq = (qs.get("file") or [""])[0]
                limit = int((qs.get("limit") or ["20"])[0])
                self._send_json(blame_file(store, fq, limit=min(limit, 100)))
                return

            if path == "/api/distill":
                proj = (qs.get("project") or [""])[0]
                fmt = (qs.get("format") or ["markdown"])[0]
                content = distill_project_memory(store, proj, fmt=fmt)
                self._send_json({"project": proj, "content": content})
                return

            if path == "/api/compare":
                lid = (qs.get("left") or [""])[0]
                rid = (qs.get("right") or [""])[0]
                left = store.get_session(lid) if lid else None
                right = store.get_session(rid) if rid else None
                if left is None or right is None:
                    self._send_json({"error": "Both left and right sessions must exist"}, status=404)
                    return
                self._send_json(compare_sessions(left, right))
                return

            if path == "/api/tags":
                self._send_json(store.list_tags())
                return

            if path == "/api/prompts":
                agent = (qs.get("agent") or [None])[0]
                project = (qs.get("project") or [None])[0]
                since = (qs.get("since") or [None])[0]
                category = (qs.get("category") or [None])[0]
                limit = int((qs.get("limit") or ["40"])[0])
                self._send_json(
                    extract_prompts(
                        store,
                        agent=agent,
                        project=project,
                        since=since,
                        category=category,
                        limit=min(limit, 100),
                    )
                )
                return

            if path == "/api/commands":
                q = (qs.get("q") or [None])[0]
                agent = (qs.get("agent") or [None])[0]
                project = (qs.get("project") or [None])[0]
                since = (qs.get("since") or [None])[0]
                status = (qs.get("status") or [None])[0]
                limit = int((qs.get("limit") or ["60"])[0])
                self._send_json(
                    extract_commands(
                        store,
                        query=q,
                        agent=agent,
                        project=project,
                        since=since,
                        status=status,
                        limit=min(limit, 200),
                    )
                )
                return

            if path == "/api/tools":
                agent = (qs.get("agent") or [None])[0]
                project = (qs.get("project") or [None])[0]
                since = (qs.get("since") or [None])[0]
                failed_only = (qs.get("failed") or ["0"])[0] in ("1", "true", "yes")
                limit = int((qs.get("limit") or ["30"])[0])
                self._send_json(
                    compute_tool_telemetry(
                        store,
                        agent=agent,
                        project=project,
                        since=since,
                        failed_only=failed_only,
                        limit=min(limit, 100),
                    )
                )
                return

            if path == "/api/projects":
                sort_by = (qs.get("sort") or ["cost"])[0]
                agent = (qs.get("agent") or [None])[0]
                since = (qs.get("since") or [None])[0]
                limit = int((qs.get("limit") or ["30"])[0])
                self._send_json(
                    list_project_portfolio(
                        store,
                        sort_by=sort_by,
                        agent=agent,
                        since=since,
                        limit=min(limit, 100),
                    )
                )
                return

            if path == "/api/whatif":
                raw_models = (qs.get("models") or [""])[0]
                models_arg = [m.strip() for m in raw_models.split(",") if m.strip()] if raw_models else None
                agent = (qs.get("agent") or [None])[0]
                project = (qs.get("project") or [None])[0]
                since = (qs.get("since") or [None])[0]
                self._send_json(
                    simulate_model_costs(
                        store,
                        models=models_arg,
                        agent=agent,
                        project=project,
                        since=since,
                    )
                )
                return

            if path == "/api/report":
                fmt = (qs.get("format") or ["html"])[0].lower()
                agent = (qs.get("agent") or [None])[0]
                project = (qs.get("project") or [None])[0]
                since = (qs.get("since") or [None])[0]
                data = build_report_data(store, agent=agent, project=project, since=since)
                if fmt == "json":
                    self._send_json(data)
                elif fmt in ("md", "markdown"):
                    self._send_bytes(
                        render_report_markdown(data).encode("utf-8"),
                        "text/markdown; charset=utf-8",
                        extra_headers={"Content-Disposition": 'attachment; filename="session-loom-report.md"'},
                    )
                else:
                    self._send_bytes(
                        render_report_html(data).encode("utf-8"),
                        "text/html; charset=utf-8",
                        extra_headers={"Content-Disposition": 'attachment; filename="session-loom-report.html"'},
                    )
                return

            if path == "/api/sessions":
                agent = (qs.get("agent") or [None])[0]
                project = (qs.get("project") or [None])[0]
                sort_by = (qs.get("sort") or ["recent"])[0]
                since = (qs.get("since") or [None])[0]
                has_errors = (qs.get("has_errors") or ["0"])[0] in ("1", "true", "yes")
                pinned_only = (qs.get("pinned") or ["0"])[0] in ("1", "true", "yes")
                tag = (qs.get("tag") or [None])[0]
                limit = int((qs.get("limit") or ["100"])[0])
                items = store.list_sessions(
                    agent=agent,
                    project=project,
                    sort_by=sort_by,
                    since=since,
                    has_errors=has_errors,
                    pinned_only=pinned_only,
                    tag=tag,
                    limit=min(limit, 500),
                )
                self._send_json(items)
                return

            if path == "/api/search":
                q = (qs.get("q") or [""])[0]
                agent = (qs.get("agent") or [None])[0]
                project = (qs.get("project") or [None])[0]
                since = (qs.get("since") or [None])[0]
                role = (qs.get("role") or [None])[0]
                regex_flag = (qs.get("regex") or ["0"])[0] in ("1", "true", "yes")
                limit = int((qs.get("limit") or ["30"])[0])
                try:
                    hits = store.search(
                        q,
                        agent=agent,
                        project=project,
                        since=since,
                        role=role,
                        regex=regex_flag,
                        limit=min(limit, 100),
                    )
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, status=400)
                    return
                self._send_json(
                    [
                        {**h.to_dict(), "snippet": redact_str(h.snippet, anonymize_home=True)}
                        for h in hits
                    ]
                )
                return

            if path.startswith("/api/sessions/"):
                tail = path[len("/api/sessions/") :]
                parts = tail.split("/")
                sid = urllib.parse.unquote(parts[0])
                sess = store.get_session(sid)
                if sess is None:
                    self._send_json({"error": "Session not found"}, status=404)
                    return

                if len(parts) == 1:
                    payload, _ = redact_session_payload(sess, redact=True)
                    payload["cache_savings_usd"] = round(estimate_cache_savings_usd(sess.model, sess.usage), 4)
                    payload["diagnostics"] = diagnose_session(sess)
                    ann = store.get_annotation(sess.id)
                    payload["pinned"] = ann["pinned"]
                    payload["tags"] = ann["tags"]
                    payload["note"] = ann["note"]
                    self._send_json(payload)
                    return

                action = parts[1]
                if action == "diagnose":
                    self._send_json(diagnose_session(sess))
                    return
                if action == "handoff":
                    fmt = (qs.get("format") or ["markdown"])[0]
                    budget = int((qs.get("budget") or ["1800"])[0])
                    brief = generate_handoff(sess, token_budget=budget, fmt=fmt, redact=True)
                    self._send_json({"session_id": sess.id, "handoff": brief})
                    return

                if action == "pr-notes":
                    collapsible = (qs.get("collapsible") or ["0"])[0] in ("1", "true", "yes")
                    res = generate_pr_notes(
                        store,
                        files=sess.files_edited or None,
                        branch=sess.git_branch or None,
                        project=sess.project or None,
                        collapsible=collapsible,
                    )
                    self._send_json({"session_id": sess.id, **res})
                    return

                if action == "export":
                    fmt = (qs.get("format") or ["html"])[0]
                    if fmt == "json":
                        js_str = export_json(sess, redact=True)
                        raw = js_str.encode("utf-8")
                        safe_name = sess.id.replace(":", "_").replace("/", "_") + ".json"
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.send_header("Content-Length", str(len(raw)))
                        self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"')
                        self.end_headers()
                        self.wfile.write(raw)
                        return
                    if fmt == "markdown":
                        md_str = export_markdown(sess, redact=True)
                        raw = md_str.encode("utf-8")
                        safe_name = sess.id.replace(":", "_").replace("/", "_") + ".md"
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", "text/markdown; charset=utf-8")
                        self.send_header("Content-Length", str(len(raw)))
                        self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"')
                        self.end_headers()
                        self.wfile.write(raw)
                        return
                    html_str = export_standalone_html(sess, redact=True)
                    safe_name = sess.id.replace(":", "_").replace("/", "_") + "-replay.html"
                    self._send_html(html_str.encode("utf-8"), filename=safe_name)
                    return

            self._send_json({"error": "Not found"}, status=404)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/sync":
                report = store.sync()
                self._send_json(
                    {
                        "scanned_sources": report.scanned_sources,
                        "indexed_sessions": report.indexed_sessions,
                        "skipped_unchanged": report.skipped_unchanged,
                        "total_sessions": report.total_sessions,
                    }
                )
                return
            if parsed.path == "/api/archive":
                self._send_json(archive_sessions(store))
                return
            if parsed.path.startswith("/api/sessions/") and parsed.path.endswith("/annotate"):
                sid = urllib.parse.unquote(
                    parsed.path[len("/api/sessions/") : -len("/annotate")]
                )
                length = int(self.headers.get("Content-Length") or "0")
                raw_body = self.rfile.read(min(length, 65536)) if length > 0 else b"{}"
                try:
                    body = json.loads(raw_body.decode("utf-8") or "{}")
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self._send_json({"error": "Invalid JSON body"}, status=400)
                    return
                if not isinstance(body, dict):
                    self._send_json({"error": "Body must be a JSON object"}, status=400)
                    return
                try:
                    updated = store.set_annotation(
                        sid,
                        pinned=body.get("pinned"),
                        tags=body["tags"] if isinstance(body.get("tags"), list) else None,
                        add_tags=body["add_tags"] if isinstance(body.get("add_tags"), list) else None,
                        remove_tags=(
                            body["remove_tags"] if isinstance(body.get("remove_tags"), list) else None
                        ),
                        note=body.get("note"),
                    )
                except KeyError:
                    self._send_json({"error": "Session not found"}, status=404)
                    return
                self._send_json(updated)
                return
            self._send_json({"error": "Not found"}, status=404)

    return LoomHandler


def serve_ui(
    store: SessionStore,
    *,
    host: str = "127.0.0.1",
    port: int = 4318,
    open_browser: bool = True,
) -> None:
    server = ThreadingHTTPServer((host, port), make_handler(store))
    url = f"http://{host}:{server.server_address[1]}"
    print(f"session-loom Web UI running at {url}  (Press Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down session-loom UI.")
    finally:
        server.server_close()
