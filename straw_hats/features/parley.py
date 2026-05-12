"""Parley — direct 1:1 conversation with a crew member."""
from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel, Field
from straw_hats.core.agent import AgentRole
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.parley")

class ParleySession(BaseModel):
    agent_role: AgentRole
    started_at: datetime = Field(default_factory=datetime.utcnow)
    messages: list[dict] = Field(default_factory=list)
    active: bool = True

class ParleyManager:
    """Manages direct 1:1 conversations with crew members."""

    def __init__(self) -> None:
        self._current: ParleySession | None = None

    @property
    def is_active(self) -> bool:
        return self._current is not None and self._current.active

    @property
    def current_agent(self) -> AgentRole | None:
        return self._current.agent_role if self._current else None

    def start_parley(self, role: AgentRole) -> ParleySession:
        """Start a direct conversation with an agent. Captain and other agents pause."""
        self._current = ParleySession(agent_role=role)
        log.info(f"Parley started with {role.value}")
        return self._current

    def end_parley(self) -> None:
        """End parley and return to normal crew mode."""
        if self._current:
            self._current.active = False
            log.info(f"Parley ended with {self._current.agent_role.value}")
            self._current = None

    def add_message(self, role: str, content: str) -> None:
        if self._current:
            self._current.messages.append({
                "role": role, "content": content,
                "timestamp": datetime.utcnow().isoformat(),
            })
