"""Cargo Manifest — tracks every file change with who, what, and why."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from pydantic import BaseModel, Field
from straw_hats.core.agent import AgentRole
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.manifest")

class ManifestEntry(BaseModel):
    file_path: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    agent: AgentRole
    action: str  # "created", "modified", "reviewed", "deleted"
    summary: str  # 1-line what they did
    reasoning: str  # Why they did it

class CargoManifest:
    """Tracks all file changes in MANIFEST.md at project root."""

    def __init__(self, project_root: Path) -> None:
        self.path = project_root / "MANIFEST.md"
        self._entries: list[ManifestEntry] = []
        if not self.path.exists():
            self.path.write_text("# CARGO MANIFEST\n\n", encoding="utf-8")

    def record(self, entry: ManifestEntry) -> None:
        """Record a file change."""
        self._entries.append(entry)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(
                f"\n## {entry.file_path}\n"
                f"| {entry.timestamp.strftime('%Y-%m-%d %H:%M')} "
                f"| {entry.agent.value} | {entry.action} | {entry.summary} | {entry.reasoning} |\n"
            )
        log.info(f"Manifest: {entry.agent.value} {entry.action} {entry.file_path}")

    def get_file_history(self, file_path: str) -> list[ManifestEntry]:
        return [e for e in self._entries if e.file_path == file_path]

    def get_agent_history(self, agent: AgentRole) -> list[ManifestEntry]:
        return [e for e in self._entries if e.agent == agent]
