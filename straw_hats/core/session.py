"""Session management — SQLite-backed with FTS5 search."""
from __future__ import annotations
import uuid
from datetime import datetime
from pathlib import Path
from pydantic import BaseModel, Field
import aiosqlite
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.core.session")


class SessionMessage(BaseModel):
    role: str
    content: str
    agent_role: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class Session(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    channel: str = "cli"
    user_id: str = "default"
    messages: list[SessionMessage] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class SessionStore:
    """SQLite-backed session storage with FTS5 full-text search."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or (Path.home() / ".ship" / "state.db")
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        """Create tables if they don't exist."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(str(self.db_path))
        await self._db.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                channel TEXT NOT NULL,
                user_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS session_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL REFERENCES sessions(id),
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                agent_role TEXT,
                timestamp TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS session_fts USING fts5(
                session_id, content, agent_role, timestamp
            );
        """)
        await self._db.commit()
        log.info(f"Session store initialized at {self.db_path}")

    async def create_session(self, channel: str = "cli", user_id: str = "default") -> Session:
        session = Session(channel=channel, user_id=user_id)
        assert self._db is not None
        await self._db.execute(
            "INSERT INTO sessions (id, channel, user_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (session.id, session.channel, session.user_id,
             session.created_at.isoformat(), session.updated_at.isoformat()),
        )
        await self._db.commit()
        return session

    async def add_message(self, session_id: str, message: SessionMessage) -> None:
        assert self._db is not None
        await self._db.execute(
            "INSERT INTO session_messages (session_id, role, content, agent_role, timestamp) VALUES (?, ?, ?, ?, ?)",
            (session_id, message.role, message.content,
             message.agent_role, message.timestamp.isoformat()),
        )
        # Also index in FTS for search
        await self._db.execute(
            "INSERT INTO session_fts (session_id, content, agent_role, timestamp) VALUES (?, ?, ?, ?)",
            (session_id, message.content, message.agent_role, message.timestamp.isoformat()),
        )
        # Update session timestamp
        await self._db.execute(
            "UPDATE sessions SET updated_at = ? WHERE id = ?",
            (datetime.utcnow().isoformat(), session_id),
        )
        await self._db.commit()

    async def get_session(self, session_id: str) -> Session | None:
        assert self._db is not None
        cursor = await self._db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
        row = await cursor.fetchone()
        if not row:
            return None
        session = Session(
            id=row[0], channel=row[1], user_id=row[2],
            created_at=datetime.fromisoformat(row[3]),
            updated_at=datetime.fromisoformat(row[4]),
        )
        # Load messages
        msg_cursor = await self._db.execute(
            "SELECT role, content, agent_role, timestamp FROM session_messages WHERE session_id = ? ORDER BY id",
            (session_id,),
        )
        for msg_row in await msg_cursor.fetchall():
            session.messages.append(SessionMessage(
                role=msg_row[0], content=msg_row[1],
                agent_role=msg_row[2], timestamp=datetime.fromisoformat(msg_row[3]),
            ))
        return session

    async def search_sessions(self, query: str, limit: int = 10) -> list[dict]:
        """FTS5 full-text search across all session messages."""
        assert self._db is not None
        cursor = await self._db.execute(
            "SELECT session_id, content, agent_role, timestamp FROM session_fts WHERE session_fts MATCH ? LIMIT ?",
            (query, limit),
        )
        results = []
        for row in await cursor.fetchall():
            results.append({
                "session_id": row[0], "excerpt": row[1][:200],
                "agent_role": row[2], "timestamp": row[3],
            })
        return results

    async def close(self) -> None:
        if self._db:
            await self._db.close()
