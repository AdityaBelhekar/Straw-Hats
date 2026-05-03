"""Agent factory — creates the right agent class for each role."""
from __future__ import annotations
from straw_hats.core.agent import AgentRole, AgentConfig, BaseAgent
from straw_hats.providers.base import BaseProvider
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.core.agent_factory")

# Import map — filled in Phase 2.2-2.5 as agents are created
# For now, only Captain exists
_AGENT_CLASSES: dict[AgentRole, type[BaseAgent]] = {}


def register_agent_class(role: AgentRole, cls: type[BaseAgent]) -> None:
    """Register an agent class for a role. Called at import time by each agent module."""
    _AGENT_CLASSES[role] = cls


def create_agent(role: AgentRole, config: AgentConfig, provider: BaseProvider) -> BaseAgent:
    """Create an agent instance for the given role."""
    if role not in _AGENT_CLASSES:
        raise ValueError(f"No agent class registered for role: {role}")
    agent = _AGENT_CLASSES[role](config=config, provider=provider)
    log.info(f"Created agent: {agent.display_name} (model={config.model})")
    return agent
