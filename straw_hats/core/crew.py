"""Crew registry — manages all active agents on The Ship."""
from __future__ import annotations
from straw_hats.core.agent import AgentRole, AgentConfig, BaseAgent, AgentStatus
from straw_hats.core.agent_factory import create_agent
from straw_hats.providers.base import BaseProvider
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.core.crew")


class CrewRegistry:
    """Manages all active crew members."""

    def __init__(self) -> None:
        self._agents: dict[AgentRole, BaseAgent] = {}

    def register_agent(self, config: AgentConfig, provider: BaseProvider) -> BaseAgent:
        agent = create_agent(config.role, config, provider)
        self._agents[config.role] = agent
        log.info(f"Registered crew member: {agent.display_name}")
        return agent

    def get_agent(self, role: AgentRole) -> BaseAgent | None:
        return self._agents.get(role)

    def list_agents(self) -> list[BaseAgent]:
        return list(self._agents.values())

    def active_agents(self) -> list[BaseAgent]:
        return [a for a in self._agents.values() if a.status != AgentStatus.OFFLINE]

    def remove_agent(self, role: AgentRole) -> None:
        if role in self._agents:
            del self._agents[role]
