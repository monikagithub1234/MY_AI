"""Thread-safe SQLite storage for MY AI conversations, messages, and preferences."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from config.settings import settings

_init_lock = threading.Lock()
_initialized_path: str | None = None

DEFAULT_PREFERENCES: dict[str, Any] = {
    "assistant_name": "MY AI",
    "theme": "dark",
    "ai_provider": settings.DEFAULT_AI_PROVIDER or "auto",
    "response_style": "balanced",  # concise | balanced | detailed
    "web_search_mode": "auto",     # auto | always | off
    "voice_engine": "edge",        # edge | browser | clone
    "voice_id": "en-US-AriaNeural",
    "browser_voice_name": "",
    "voice_ref_url": "",
    "voice_ref_name": "",
    "voice_ref_text": "",
    "voice_ref_consent": False,
    "voice_speed": 1.0,
    "voice_pitch": 0,              # -20..+20 percent for edge-tts (mapped for browser)
    "auto_speak": True,
    "muted": False,
    "show_captions": True,
    "avatar_url": "",
    "avatar_style": "frame",       # frame | orb | portrait
    "avatar_fit_y": 22,            # face vertical focus %
    "reduced_motion": False,
    "ui_mode": "split",            # split | call
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    settings.ensure_directories()
    conn = sqlite3.connect(str(settings.DATABASE_PATH), timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    init_db()
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(force: bool = False) -> None:
    """Create database tables if missing (safe to call repeatedly)."""
    global _initialized_path
    db_path = str(settings.DATABASE_PATH)
    with _init_lock:
        if not force and _initialized_path == db_path and settings.DATABASE_PATH.exists():
            return
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
                    content TEXT NOT NULL,
                    provider TEXT DEFAULT '',
                    model TEXT DEFAULT '',
                    sources_json TEXT DEFAULT '[]',
                    input_mode TEXT DEFAULT 'text',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                    ON messages(conversation_id, created_at);

                CREATE TABLE IF NOT EXISTS preferences (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.commit()
            _initialized_path = db_path
        finally:
            conn.close()


def create_conversation(title: str = "New Conversation") -> dict[str, Any]:
    cid = uuid.uuid4().hex
    now = utc_now_iso()
    clean_title = (title or "New Conversation").strip()[:90]
    with get_db() as conn:
        conn.execute(
            "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (cid, clean_title, now, now),
        )
    return {"id": cid, "title": clean_title, "created_at": now, "updated_at": now, "message_count": 0}


def list_conversations(query: str = "", limit: int = 80) -> list[dict[str, Any]]:
    q = (query or "").strip().lower()
    with get_db() as conn:
        if q:
            like = f"%{q}%"
            rows = conn.execute(
                """
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       COUNT(m.id) AS message_count,
                       (SELECT content FROM messages m2 WHERE m2.conversation_id = c.id ORDER BY m2.created_at DESC LIMIT 1) AS preview
                FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                WHERE LOWER(c.title) LIKE ?
                   OR EXISTS (
                       SELECT 1 FROM messages ms
                       WHERE ms.conversation_id = c.id AND LOWER(ms.content) LIKE ?
                   )
                GROUP BY c.id
                ORDER BY c.updated_at DESC
                LIMIT ?
                """,
                (like, like, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       COUNT(m.id) AS message_count,
                       (SELECT content FROM messages m2 WHERE m2.conversation_id = c.id ORDER BY m2.created_at DESC LIMIT 1) AS preview
                FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                GROUP BY c.id
                ORDER BY c.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "message_count": r["message_count"],
            "preview": (r["preview"] or "")[:110],
        }
        for r in rows
    ]


def get_conversation(conversation_id: str) -> dict[str, Any] | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
            (conversation_id,),
        ).fetchone()
    if not row:
        return None
    return dict(row)


def update_conversation_title(conversation_id: str, title: str) -> None:
    now = utc_now_iso()
    clean_title = (title or "New Conversation").strip()[:90]
    with get_db() as conn:
        conn.execute(
            "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
            (clean_title, now, conversation_id),
        )


def touch_conversation(conversation_id: str) -> None:
    with get_db() as conn:
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (utc_now_iso(), conversation_id),
        )


def delete_conversation(conversation_id: str) -> bool:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
    return cur.rowcount > 0


def clear_all_conversations() -> int:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM conversations")
    return cur.rowcount


def clear_conversation_messages(conversation_id: str) -> int:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (utc_now_iso(), conversation_id),
        )
    return cur.rowcount


def add_message(
    conversation_id: str,
    role: str,
    content: str,
    provider: str = "",
    model: str = "",
    sources: list[dict[str, Any]] | None = None,
    input_mode: str = "text",
) -> dict[str, Any]:
    mid = uuid.uuid4().hex
    now = utc_now_iso()
    sources_list = sources or []
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO messages
                (id, conversation_id, role, content, provider, model, sources_json, input_mode, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mid,
                conversation_id,
                role,
                content,
                provider,
                model,
                json.dumps(sources_list, ensure_ascii=False),
                input_mode,
                now,
            ),
        )
        conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))
    return {
        "id": mid,
        "conversation_id": conversation_id,
        "role": role,
        "content": content,
        "provider": provider,
        "model": model,
        "sources": sources_list,
        "input_mode": input_mode,
        "created_at": now,
    }


def get_messages(conversation_id: str, limit: int = 200) -> list[dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, conversation_id, role, content, provider, model, sources_json, input_mode, created_at
            FROM messages
            WHERE conversation_id = ?
            ORDER BY created_at ASC, rowid ASC
            LIMIT ?
            """,
            (conversation_id, limit),
        ).fetchall()
    result = []
    for r in rows:
        try:
            sources = json.loads(r["sources_json"] or "[]")
        except json.JSONDecodeError:
            sources = []
        result.append(
            {
                "id": r["id"],
                "conversation_id": r["conversation_id"],
                "role": r["role"],
                "content": r["content"],
                "provider": r["provider"] or "",
                "model": r["model"] or "",
                "sources": sources if isinstance(sources, list) else [],
                "input_mode": r["input_mode"] or "text",
                "created_at": r["created_at"],
            }
        )
    return result


def delete_last_assistant_message(conversation_id: str) -> dict[str, Any] | None:
    """Remove the trailing assistant message to cleanly regenerate it."""
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT id, role FROM messages
            WHERE conversation_id = ?
            ORDER BY created_at DESC, rowid DESC
            LIMIT 1
            """,
            (conversation_id,),
        ).fetchone()
        if not row or row["role"] != "assistant":
            return None
        conn.execute("DELETE FROM messages WHERE id = ?", (row["id"],))
        return {"id": row["id"]}


def get_preferences() -> dict[str, Any]:
    prefs = dict(DEFAULT_PREFERENCES)
    with get_db() as conn:
        rows = conn.execute("SELECT key, value_json FROM preferences").fetchall()
    for row in rows:
        key = row["key"]
        if key in DEFAULT_PREFERENCES:
            try:
                prefs[key] = json.loads(row["value_json"])
            except json.JSONDecodeError:
                continue
    return prefs


def save_preferences(updates: dict[str, Any]) -> dict[str, Any]:
    now = utc_now_iso()
    allowed = set(DEFAULT_PREFERENCES.keys())
    with get_db() as conn:
        for key, value in updates.items():
            if key not in allowed:
                continue
            conn.execute(
                """
                INSERT INTO preferences (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_at = excluded.updated_at
                """,
                (key, json.dumps(value, ensure_ascii=False), now),
            )
    return get_preferences()


def export_all_data() -> dict[str, Any]:
    conversations = list_conversations(limit=500)
    full = []
    for conv in conversations:
        item = dict(conv)
        item["messages"] = get_messages(conv["id"], limit=500)
        full.append(item)
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "exported_at": utc_now_iso(),
        "preferences": get_preferences(),
        "conversations": full,
    }
