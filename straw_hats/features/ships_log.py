"""Ship's Log — append-only record of all significant decisions."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from pydantic import BaseModel, Field
from straw_hats.core.agent import AgentRole
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.ships_log")

class LogEntry(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    event_type: str  # "architecture_decision", "mutiny_resolved", "constitution_amendment", "sos", "bounty_completed", "shore_leave_summary"
    agent: AgentRole | None = None
    title: str
    content: str
    metadata: dict = Field(default_factory=dict)

class ShipsLog:
    """Append-only decision log. Written to markdown + stored in SQLite (in memory for now)."""

    def __init__(self, log_path: Path | None = None) -> None:
        self.log_path = log_path or (Path.home() / ".ship" / "manifests" / "SHIP_LOG.md")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._entries: list[LogEntry] = []

    def append(self, entry: LogEntry) -> None:
        """Append entry to log (memory + markdown file)."""
        self._entries.append(entry)
        # Write to markdown
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(f"\n## {entry.timestamp.strftime('%Y-%m-%d %H:%M')} — {entry.title}\n")
            f.write(f"**Type:** {entry.event_type}\n")
            if entry.agent:
                agent_val = getattr(entry.agent, "value", entry.agent)
                f.write(f"**Agent:** {agent_val}\n")
            f.write(f"{entry.content}\n\n---\n")
        log.info(f"Ship's Log: {entry.title}")

    def get_entries(self, since: datetime | None = None, agent: AgentRole | None = None) -> list[LogEntry]:
        results = self._entries
        if since:
            results = [e for e in results if e.timestamp >= since]
        if agent:
            results = [e for e in results if e.agent == agent]
        return results
