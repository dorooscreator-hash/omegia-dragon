"""SQLite persistence layer for Omegia Dragon (ready to swap to PostgreSQL in 2028)."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import get_settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'web',
    external_id TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'web',
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    tool_name TEXT,
    metadata_json TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at);

CREATE TABLE IF NOT EXISTS reminders (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'web',
    target_id TEXT,
    title TEXT NOT NULL,
    note TEXT,
    due_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    sent_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(status, due_at);

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'web',
    action_type TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    result_text TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_approvals_status ON approvals(status, created_at);

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT,
    entry_file TEXT NOT NULL DEFAULT 'index.html',
    files_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    channel TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT,
    created_at TEXT NOT NULL
);
"""


def get_db_path() -> Path:
    return get_settings().db_path


@contextmanager
def db_conn() -> Iterator[sqlite3.Connection]:
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db_conn() as conn:
        conn.executescript(SCHEMA_SQL)


def log_audit(channel: str, actor: str, action: str, detail: str = "") -> None:
    with db_conn() as conn:
        conn.execute(
            "INSERT INTO audit_logs (id, channel, actor, action, detail, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (new_id("aud"), channel, actor, action, detail, utc_now_iso()),
        )


def save_message(
    session_id: str,
    channel: str,
    role: str,
    content: str,
    tool_name: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    msg_id = new_id("msg")
    now = utc_now_iso()
    meta_json = json.dumps(metadata or {}, ensure_ascii=False)
    with db_conn() as conn:
        conn.execute(
            """
            INSERT INTO messages (id, session_id, channel, role, content, tool_name, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (msg_id, session_id, channel, role, content, tool_name, meta_json, now),
        )
    return {
        "id": msg_id,
        "session_id": session_id,
        "channel": channel,
        "role": role,
        "content": content,
        "tool_name": tool_name,
        "metadata": metadata or {},
        "created_at": now,
    }


def list_messages(session_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with db_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM (
                SELECT * FROM messages WHERE session_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?
            ) sub ORDER BY created_at ASC, rowid ASC
            """,
            (session_id, limit),
        ).fetchall()
    out = []
    for r in rows:
        out.append(
            {
                "id": r["id"],
                "session_id": r["session_id"],
                "channel": r["channel"],
                "role": r["role"],
                "content": r["content"],
                "tool_name": r["tool_name"],
                "metadata": json.loads(r["metadata_json"] or "{}"),
                "created_at": r["created_at"],
            }
        )
    return out


def clear_messages(session_id: str) -> None:
    with db_conn() as conn:
        conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))


def create_reminder_row(
    session_id: str,
    channel: str,
    title: str,
    due_at: str,
    note: str = "",
    target_id: str | None = None,
) -> dict[str, Any]:
    rid = new_id("rem")
    now = utc_now_iso()
    with db_conn() as conn:
        conn.execute(
            """
            INSERT INTO reminders (id, session_id, channel, target_id, title, note, due_at, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (rid, session_id, channel, target_id, title, note, due_at, now),
        )
    return {
        "id": rid,
        "session_id": session_id,
        "channel": channel,
        "target_id": target_id,
        "title": title,
        "note": note,
        "due_at": due_at,
        "status": "pending",
        "created_at": now,
        "sent_at": None,
    }


def list_reminders(status: str | None = None) -> list[dict[str, Any]]:
    with db_conn() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE status = ? ORDER BY due_at ASC", (status,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM reminders ORDER BY CASE status WHEN 'pending' THEN 0 WHEN 'due' THEN 1 ELSE 2 END, due_at ASC"
            ).fetchall()
    return [dict(r) for r in rows]


def mark_reminder_status(reminder_id: str, status: str) -> dict[str, Any] | None:
    sent_at = utc_now_iso() if status in {"sent", "done"} else None
    with db_conn() as conn:
        if sent_at:
            conn.execute(
                "UPDATE reminders SET status = ?, sent_at = ? WHERE id = ?",
                (status, sent_at, reminder_id),
            )
        else:
            conn.execute(
                "UPDATE reminders SET status = ? WHERE id = ?",
                (status, reminder_id),
            )
        row = conn.execute(
            "SELECT * FROM reminders WHERE id = ?", (reminder_id,)
        ).fetchone()
    return dict(row) if row else None


def delete_reminder_row(reminder_id: str) -> bool:
    with db_conn() as conn:
        cur = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
    return cur.rowcount > 0


def create_approval_row(
    session_id: str,
    channel: str,
    action_type: str,
    title: str,
    summary: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    aid = new_id("apr")
    now = utc_now_iso()
    with db_conn() as conn:
        conn.execute(
            """
            INSERT INTO approvals (id, session_id, channel, action_type, title, summary, payload_json, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                aid,
                session_id,
                channel,
                action_type,
                title,
                summary,
                json.dumps(payload, ensure_ascii=False),
                now,
            ),
        )
    return {
        "id": aid,
        "session_id": session_id,
        "channel": channel,
        "action_type": action_type,
        "title": title,
        "summary": summary,
        "payload": payload,
        "status": "pending",
        "result_text": None,
        "created_at": now,
        "decided_at": None,
    }


def list_approvals(status: str | None = None) -> list[dict[str, Any]]:
    with db_conn() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE status = ? ORDER BY created_at DESC",
                (status,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM approvals ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END, created_at DESC"
            ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["payload"] = json.loads(item.pop("payload_json") or "{}")
        out.append(item)
    return out


def get_approval_row(approval_id: str) -> dict[str, Any] | None:
    with db_conn() as conn:
        row = conn.execute(
            "SELECT * FROM approvals WHERE id = ?", (approval_id,)
        ).fetchone()
    if not row:
        return None
    item = dict(row)
    item["payload"] = json.loads(item.pop("payload_json") or "{}")
    return item


def update_approval_decision(
    approval_id: str, status: str, result_text: str
) -> dict[str, Any] | None:
    now = utc_now_iso()
    with db_conn() as conn:
        conn.execute(
            "UPDATE approvals SET status = ?, result_text = ?, decided_at = ? WHERE id = ?",
            (status, result_text, now, approval_id),
        )
    return get_approval_row(approval_id)


def upsert_project_row(
    slug: str,
    title: str,
    description: str,
    files: list[str],
    entry_file: str = "index.html",
) -> dict[str, Any]:
    now = utc_now_iso()
    files_json = json.dumps(files, ensure_ascii=False)
    with db_conn() as conn:
        existing = conn.execute(
            "SELECT id, created_at FROM projects WHERE slug = ?", (slug,)
        ).fetchone()
        if existing:
            pid = existing["id"]
            created_at = existing["created_at"]
            conn.execute(
                "UPDATE projects SET title = ?, description = ?, entry_file = ?, files_json = ?, updated_at = ? WHERE id = ?",
                (title, description, entry_file, files_json, now, pid),
            )
        else:
            pid = new_id("prj")
            created_at = now
            conn.execute(
                """
                INSERT INTO projects (id, slug, title, description, entry_file, files_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (pid, slug, title, description, entry_file, files_json, created_at, now),
            )
    return {
        "id": pid,
        "slug": slug,
        "title": title,
        "description": description,
        "entry_file": entry_file,
        "files": files,
        "preview_url": f"/sandbox/{slug}/{entry_file}",
        "created_at": created_at,
        "updated_at": now,
    }


def list_projects() -> list[dict[str, Any]]:
    with db_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM projects ORDER BY updated_at DESC"
        ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["files"] = json.loads(item.pop("files_json") or "[]")
        item["preview_url"] = f"/sandbox/{item['slug']}/{item['entry_file']}"
        out.append(item)
    return out


def list_audit_logs(limit: int = 40) -> list[dict[str, Any]]:
    with db_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_stats() -> dict[str, int]:
    with db_conn() as conn:
        msgs = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        pending_rem = conn.execute(
            "SELECT COUNT(*) FROM reminders WHERE status IN ('pending', 'due')"
        ).fetchone()[0]
        pending_apr = conn.execute(
            "SELECT COUNT(*) FROM approvals WHERE status = 'pending'"
        ).fetchone()[0]
        projects = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    return {
        "messages": msgs,
        "pending_reminders": pending_rem,
        "pending_approvals": pending_apr,
        "projects": projects,
    }
