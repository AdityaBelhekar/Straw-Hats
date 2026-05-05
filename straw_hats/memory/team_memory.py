"""Team working memory — shared across all crew members."""
from __future__ import annotations
from pathlib import Path
from straw_hats.memory.agent_memory import AgentMemory, MemoryResult


class TeamMemory(AgentMemory):
    """Shared team memory. Larger limit. Captain-only delete."""

    MEMORY_LIMIT = 5000
    USER_LIMIT = 0  # Team memory has no user profile

    def __init__(self, base_dir: Path | None = None) -> None:
        team_dir = (base_dir or Path.home() / ".ship" / "memories") / "team"
        super().__init__(role="team", base_dir=team_dir.parent)

    def remove(self, target, text, requester_role: str = "Captain"):
        """Only Captain can remove team memory entries."""
        if requester_role != "Captain":
            return MemoryResult(
                success=False, message="Only Captain can remove team memory",
                usage=self.usage(target),
            )
        return super().remove(target, text)
