"""Bounty Board — persistent task management system."""
from __future__ import annotations
from datetime import datetime
from enum import Enum
from pathlib import Path
from pydantic import BaseModel, Field
import aiosqlite
from straw_hats.core.agent import AgentRole
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.bounty_board")

class BountyStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    REVIEW = "review"
    DONE = "done"
    CANCELLED = "cancelled"

class Bounty(BaseModel):
    id: int = 0  # auto-increment from DB
    title: str
    description: str = ""
    assigned_to: AgentRole | None = None
    status: BountyStatus = BountyStatus.OPEN
    priority: int = 3  # 1 (highest) to 5 (lowest)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None
    parent_id: int | None = None  # for sub-bounties
    tags: list[str] = Field(default_factory=list)
    session_id: str | None = None

class BountyBoard:
    """SQLite-backed persistent bounty board."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or (Path.home() / ".ship" / "state.db")
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        # Create parent directory if it doesn't exist
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(str(self.db_path))
        await self._db.execute("""
            CREATE TABLE IF NOT EXISTS bounties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                assigned_to TEXT,
                status TEXT DEFAULT 'open',
                priority INTEGER DEFAULT 3,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT,
                parent_id INTEGER,
                tags TEXT DEFAULT '[]',
                session_id TEXT
            )
        """)
        await self._db.commit()

    async def add(self, bounty: Bounty) -> Bounty:
        assert self._db
        cursor = await self._db.execute(
            """INSERT INTO bounties (title, description, assigned_to, status, priority,
               created_at, updated_at, parent_id, tags, session_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (bounty.title, bounty.description,
             bounty.assigned_to.value if bounty.assigned_to else None,
             bounty.status.value, bounty.priority,
             bounty.created_at.isoformat(), bounty.updated_at.isoformat(),
             bounty.parent_id, str(bounty.tags), bounty.session_id),
        )
        await self._db.commit()
        bounty.id = cursor.lastrowid or 0
        log.info(f"Bounty #{bounty.id} created: {bounty.title}")
        return bounty

    async def get(self, bounty_id: int) -> Bounty | None:
        assert self._db
        cursor = await self._db.execute("SELECT * FROM bounties WHERE id = ?", (bounty_id,))
        row = await cursor.fetchone()
        return self._row_to_bounty(row) if row else None

    async def list_bounties(self, status: BountyStatus | None = None) -> list[Bounty]:
        assert self._db
        if status:
            cursor = await self._db.execute(
                "SELECT * FROM bounties WHERE status = ? ORDER BY priority, id", (status.value,))
        else:
            cursor = await self._db.execute("SELECT * FROM bounties ORDER BY priority, id")
        return [self._row_to_bounty(r) for r in await cursor.fetchall()]

    async def assign(self, bounty_id: int, agent: AgentRole) -> Bounty | None:
        assert self._db
        await self._db.execute(
            "UPDATE bounties SET assigned_to = ?, status = 'in_progress', updated_at = ? WHERE id = ?",
            (agent.value, datetime.utcnow().isoformat(), bounty_id))
        await self._db.commit()
        return await self.get(bounty_id)

    async def complete(self, bounty_id: int) -> Bounty | None:
        assert self._db
        now = datetime.utcnow().isoformat()
        await self._db.execute(
            "UPDATE bounties SET status = 'done', completed_at = ?, updated_at = ? WHERE id = ?",
            (now, now, bounty_id))
        await self._db.commit()
        return await self.get(bounty_id)

    def _row_to_bounty(self, row) -> Bounty:
        import ast
        try:
            tags = ast.literal_eval(row[10]) if row[10] else []
        except Exception:
            tags = []

        return Bounty(
            id=row[0], title=row[1], description=row[2],
            assigned_to=AgentRole(row[3]) if row[3] else None,
            status=BountyStatus(row[4]), priority=row[5],
            created_at=datetime.fromisoformat(row[6]),
            updated_at=datetime.fromisoformat(row[7]),
            completed_at=datetime.fromisoformat(row[8]) if row[8] else None,
            parent_id=row[9],
            tags=tags,
            session_id=row[11],
        )

    async def close(self) -> None:
        if self._db:
            await self._db.close()
