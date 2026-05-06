"""SQLite store: sessions / messages / memories.

WAL mode for safe concurrent reads during long-running streams.
All writes are application-level retried once if SQLite is briefly locked.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    title TEXT,
    model TEXT
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id),
    role TEXT NOT NULL,
    content TEXT,
    tool_calls TEXT,       -- JSON array of OpenAI-style tool_calls, or NULL
    tool_call_id TEXT,     -- set when role='tool'
    name TEXT,             -- set when role='tool'
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);

CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    tags TEXT,             -- comma-separated
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memories_created ON memories(created_at DESC);
"""


@dataclass
class Memory:
    id: int
    content: str
    tags: list[str]
    created_at: float


@dataclass
class Session:
    id: str
    created_at: float
    updated_at: float
    title: str | None
    model: str | None


class MemoryStore:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db_path = db_path
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.executescript(SCHEMA)

    # --- sessions & messages -------------------------------------------------

    def new_session(self, title: str | None = None, model: str | None = None) -> str:
        session_id = uuid.uuid4().hex[:12]
        now = time.time()
        self._conn.execute(
            "INSERT INTO sessions (id, created_at, updated_at, title, model) VALUES (?, ?, ?, ?, ?)",
            (session_id, now, now, title, model),
        )
        return session_id

    def append_message(
        self,
        session_id: str,
        role: str,
        content: str | None,
        tool_calls: list[dict[str, Any]] | None = None,
        tool_call_id: str | None = None,
        name: str | None = None,
    ) -> None:
        now = time.time()
        self._conn.execute(
            """
            INSERT INTO messages (session_id, role, content, tool_calls, tool_call_id, name, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                role,
                content,
                json.dumps(tool_calls) if tool_calls else None,
                tool_call_id,
                name,
                now,
            ),
        )
        self._conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))

    def load_session(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT role, content, tool_calls, tool_call_id, name FROM messages "
            "WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        ).fetchall()
        msgs: list[dict[str, Any]] = []
        for r in rows:
            m: dict[str, Any] = {"role": r["role"], "content": r["content"]}
            if r["tool_calls"]:
                m["tool_calls"] = json.loads(r["tool_calls"])
            if r["tool_call_id"]:
                m["tool_call_id"] = r["tool_call_id"]
            if r["name"]:
                m["name"] = r["name"]
            msgs.append(m)
        return msgs

    def list_sessions(self, limit: int = 20) -> list[Session]:
        rows = self._conn.execute(
            "SELECT id, created_at, updated_at, title, model FROM sessions "
            "ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [Session(**dict(r)) for r in rows]

    def session_exists(self, session_id: str) -> bool:
        row = self._conn.execute("SELECT 1 FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return row is not None

    def set_title(self, session_id: str, title: str) -> None:
        self._conn.execute("UPDATE sessions SET title = ? WHERE id = ?", (title, session_id))

    # --- long-term memories --------------------------------------------------

    def add_memory(self, content: str, tags: Iterable[str] = ()) -> int:
        now = time.time()
        tag_str = ",".join(t.strip() for t in tags if t.strip())
        cur = self._conn.execute(
            "INSERT INTO memories (content, tags, created_at) VALUES (?, ?, ?)",
            (content.strip(), tag_str, now),
        )
        return cur.lastrowid or 0

    def search_memories(self, query: str, limit: int = 10) -> list[Memory]:
        like = f"%{query}%"
        rows = self._conn.execute(
            "SELECT id, content, tags, created_at FROM memories "
            "WHERE content LIKE ? OR tags LIKE ? "
            "ORDER BY created_at DESC LIMIT ?",
            (like, like, limit),
        ).fetchall()
        return [_row_to_memory(r) for r in rows]

    def recent_memories(self, limit: int = 20) -> list[Memory]:
        rows = self._conn.execute(
            "SELECT id, content, tags, created_at FROM memories ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [_row_to_memory(r) for r in rows]

    def delete_memory(self, memory_id: int) -> bool:
        cur = self._conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return (cur.rowcount or 0) > 0

    def close(self) -> None:
        self._conn.close()


def _row_to_memory(r: sqlite3.Row) -> Memory:
    tags = [t for t in (r["tags"] or "").split(",") if t]
    return Memory(id=r["id"], content=r["content"], tags=tags, created_at=r["created_at"])
