"""Council Memory — persist every council as a first-class record (§15).

Every council's full outcome is stored so reconciliations are never thrown
away (fixes Pain 5) and future councils can be *seeded* from past ones.

Storage:
- SQLite table ``councils`` holds the full serialized :class:`CouncilResult`.
- An FTS5 table gives keyword search across objective + answer + reports.
- A small in-DB vector index (a dependency-free hashing embedder + cosine
  similarity) gives semantic recall. The embedder is pluggable, so a real
  sentence-transformer can drop in later without touching callers.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

import aiosqlite
from pydantic import BaseModel, Field

from straw_hats.core.logging import get_logger
from straw_hats.features.council.schemas import CouncilResult

log = get_logger("straw_hats.features.council.memory")


class Embedder(Protocol):
    dim: int

    def embed(self, text: str) -> list[float]: ...


class HashingEmbedder:
    """Deterministic bag-of-words hashing embedder with L2-normalized output.

    Not as strong as a learned model, but dependency-free, deterministic, and
    good enough for local semantic recall. Swap in a real embedder by passing
    anything satisfying :class:`Embedder` to :class:`CouncilStore`.
    """

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            digest = hashlib.md5(token.encode()).hexdigest()
            vec[int(digest, 16) % self.dim] += 1.0
        norm = math.sqrt(sum(x * x for x in vec))
        if norm > 0:
            vec = [x / norm for x in vec]
        return vec


class CouncilSummary(BaseModel):
    """Lightweight council listing row."""

    council_id: str
    objective: str
    final_answer: str = ""
    consensus_meter: float = 1.0
    participants: list[str] = Field(default_factory=list)
    actual_cost: float = 0.0
    created_at: str = ""


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))  # inputs are L2-normalized


def _searchable_text(result: CouncilResult) -> str:
    parts = [result.objective.objective, result.final_answer]
    for r in result.reports:
        if r.summary:
            parts.append(r.summary)
        if r.recommendation:
            parts.append(r.recommendation)
    if result.votes:
        for o in result.votes.outcomes:
            parts.append(o.point.statement)
    parts.extend(result.dissent)
    return "\n".join(p for p in parts if p)


class CouncilStore:
    """SQLite-backed store for councils with FTS5 + vector recall."""

    def __init__(
        self, db_path: Path | None = None, embedder: Embedder | None = None
    ) -> None:
        self.db_path = db_path or (Path.home() / ".straw_hats" / "councils.db")
        self.embedder = embedder or HashingEmbedder()
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(str(self.db_path))
        await self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS councils (
                id TEXT PRIMARY KEY,
                objective TEXT NOT NULL,
                final_answer TEXT NOT NULL,
                consensus_meter REAL NOT NULL,
                participants TEXT NOT NULL,
                actual_cost REAL NOT NULL,
                created_at TEXT NOT NULL,
                data TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS council_fts USING fts5(
                council_id, objective, content
            );
            CREATE TABLE IF NOT EXISTS council_vectors (
                council_id TEXT PRIMARY KEY,
                vector TEXT NOT NULL
            );
            """
        )
        await self._db.commit()
        log.info(f"Council store initialized at {self.db_path}")

    # -- write -------------------------------------------------------------

    async def save(self, result: CouncilResult) -> str:
        """Persist a council (row + FTS + vector). Returns its id."""
        assert self._db is not None
        created_at = datetime.now(timezone.utc).isoformat()
        content = _searchable_text(result)
        data = json.dumps(result.model_dump(mode="json"))

        await self._db.execute(
            "INSERT OR REPLACE INTO councils "
            "(id, objective, final_answer, consensus_meter, participants, "
            "actual_cost, created_at, data) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                result.council_id,
                result.objective.objective,
                result.final_answer,
                result.consensus_meter,
                json.dumps(result.participants),
                result.actual_cost,
                created_at,
                data,
            ),
        )
        # Keep the FTS + vector rows unique per council on re-save.
        await self._db.execute(
            "DELETE FROM council_fts WHERE council_id = ?", (result.council_id,)
        )
        await self._db.execute(
            "INSERT INTO council_fts (council_id, objective, content) VALUES (?, ?, ?)",
            (result.council_id, result.objective.objective, content),
        )
        vector = self.embedder.embed(f"{result.objective.objective}\n{content}")
        await self._db.execute(
            "INSERT OR REPLACE INTO council_vectors (council_id, vector) VALUES (?, ?)",
            (result.council_id, json.dumps(vector)),
        )
        await self._db.commit()
        log.info(f"Saved council {result.council_id}")
        return result.council_id

    # -- read --------------------------------------------------------------

    async def get(self, council_id: str) -> CouncilResult | None:
        assert self._db is not None
        cursor = await self._db.execute(
            "SELECT data FROM councils WHERE id = ?", (council_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return CouncilResult(**json.loads(row[0]))

    async def recent(self, limit: int = 20) -> list[CouncilSummary]:
        assert self._db is not None
        cursor = await self._db.execute(
            "SELECT id, objective, final_answer, consensus_meter, participants, "
            "actual_cost, created_at FROM councils ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        return [self._summary_row(row) for row in await cursor.fetchall()]

    async def search(self, query: str, limit: int = 10) -> list[CouncilSummary]:
        """FTS5 keyword search across objective + report content."""
        assert self._db is not None
        try:
            cursor = await self._db.execute(
                "SELECT c.id, c.objective, c.final_answer, c.consensus_meter, "
                "c.participants, c.actual_cost, c.created_at "
                "FROM council_fts f JOIN councils c ON c.id = f.council_id "
                "WHERE council_fts MATCH ? LIMIT ?",
                (query, limit),
            )
        except aiosqlite.OperationalError:
            # A malformed FTS query (stray operators) shouldn't raise to callers.
            return []
        return [self._summary_row(row) for row in await cursor.fetchall()]

    async def semantic_search(
        self, query: str, limit: int = 5
    ) -> list[CouncilSummary]:
        """Vector cosine recall over stored councils (most similar first)."""
        assert self._db is not None
        q = self.embedder.embed(query)
        cursor = await self._db.execute(
            "SELECT council_id, vector FROM council_vectors"
        )
        scored: list[tuple[float, str]] = []
        for council_id, vector_json in await cursor.fetchall():
            score = _cosine(q, json.loads(vector_json))
            if score > 0:
                scored.append((score, council_id))
        scored.sort(reverse=True)

        results: list[CouncilSummary] = []
        for _, council_id in scored[:limit]:
            row = await self._db.execute(
                "SELECT id, objective, final_answer, consensus_meter, participants, "
                "actual_cost, created_at FROM councils WHERE id = ?",
                (council_id,),
            )
            fetched = await row.fetchone()
            if fetched:
                results.append(self._summary_row(fetched))
        return results

    async def seed_context(self, prompt: str, limit: int = 1) -> str:
        """A compact block seeding a new council with relevant past conclusions.

        Returns "" when nothing relevant is stored, so callers can append it
        unconditionally.
        """
        matches = await self.semantic_search(prompt, limit=limit)
        if not matches:
            return ""
        lines = ["Relevant prior council conclusions (for context, may be stale):"]
        for m in matches:
            lines.append(
                f"- On \"{m.objective}\": {m.final_answer} "
                f"(consensus {m.consensus_meter:.0%})"
            )
        return "\n".join(lines)

    async def close(self) -> None:
        if self._db:
            await self._db.close()

    # -- helpers -----------------------------------------------------------

    @staticmethod
    def _summary_row(row) -> CouncilSummary:
        return CouncilSummary(
            council_id=row[0],
            objective=row[1],
            final_answer=row[2],
            consensus_meter=row[3],
            participants=json.loads(row[4]),
            actual_cost=row[5],
            created_at=row[6],
        )
