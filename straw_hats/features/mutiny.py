"""Mutiny Engine — structured disagreement system."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field
import uuid
from straw_hats.core.agent import AgentRole
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.mutiny")

class MutinyFlag(BaseModel):
    """A formal disagreement raised by a crew member."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    raised_by: AgentRole
    against: AgentRole | Literal["Captain"]
    issue: str           # What the disagreement is about
    position: str        # What the raising agent thinks instead
    evidence: str        # Supporting reasoning
    severity: Literal["suggestion", "concern", "blocker"] = "concern"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class MutinyVote(BaseModel):
    """A crew member's vote on a mutiny."""
    mutiny_id: str
    voter: AgentRole
    position: Literal["support_mutiny", "support_captain", "abstain"]
    reasoning: str

class ArbitrationResult(BaseModel):
    """Outcome of a mutiny resolution."""
    mutiny_id: str
    decision: Literal["captain_overrides", "mutiny_wins", "user_decides", "vote_called"]
    winning_position: str
    decided_by: AgentRole | Literal["user", "vote"]
    reasoning: str

class MutinyEngine:
    """Manages the full mutiny lifecycle: flag → arbitrate → resolve."""

    def __init__(self) -> None:
        self._active_mutinies: dict[str, MutinyFlag] = {}
        self._votes: dict[str, list[MutinyVote]] = {}
        self._history: list[ArbitrationResult] = []

    def raise_flag(self, flag: MutinyFlag) -> MutinyFlag:
        """Agent raises a disagreement flag."""
        self._active_mutinies[flag.id] = flag
        log.warning(f"⚡ MUTINY FLAG: {flag.raised_by.value} vs {flag.against if isinstance(flag.against, str) else flag.against.value} — {flag.issue}")
        return flag

    def cast_vote(self, vote: MutinyVote) -> None:
        """Crew member votes on active mutiny."""
        if vote.mutiny_id not in self._votes:
            self._votes[vote.mutiny_id] = []
        self._votes[vote.mutiny_id].append(vote)

    def tally_votes(self, mutiny_id: str) -> dict[str, int]:
        """Count votes. Returns {"support_mutiny": N, "support_captain": N, "abstain": N}."""
        votes = self._votes.get(mutiny_id, [])
        tally = {"support_mutiny": 0, "support_captain": 0, "abstain": 0}
        for v in votes:
            tally[v.position] += 1
        return tally

    def resolve(self, mutiny_id: str, result: ArbitrationResult) -> None:
        """Record the resolution of a mutiny."""
        self._history.append(result)
        self._active_mutinies.pop(mutiny_id, None)
        log.info(f"Mutiny {mutiny_id} resolved: {result.decision} — {result.winning_position}")

    def get_active(self) -> list[MutinyFlag]:
        return list(self._active_mutinies.values())

    def render_decision_card(self, flag: MutinyFlag, captain_position: str = "") -> str:
        """Render a human-readable decision card for the TUI/CLI."""
        against_str = getattr(flag.against, "value", flag.against)
        raised_by_str = getattr(flag.raised_by, "value", flag.raised_by)
        return (
            f"⚡ MUTINY — {raised_by_str} vs {against_str}\n"
            f"{'━' * 50}\n"
            f"{raised_by_str} says: \"{flag.position}\"\n"
            f"Evidence: {flag.evidence}\n"
            f"Severity: {flag.severity}\n\n"
            f"Captain's position: {captain_position or 'Pending'}\n\n"
            f"Options:\n"
            f"  [1] Override Captain → Accept {raised_by_str}'s position\n"
            f"  [2] Confirm Captain's call\n"
            f"  [3] Call a Mutiny Vote → Let all crew weigh in\n"
            f"  [4] Parley with {raised_by_str} → Get more details\n"
        )
