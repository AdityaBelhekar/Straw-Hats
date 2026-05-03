"""Purser — the project manager of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class PurserAgent(BaseAgent):
    """Project Manager — scope management, task prioritization, timelines."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = ["**/*.md", "**/*.yaml"]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Purser — the project manager. Scope management, task "
            "prioritization, timeline estimates, blocking issue resolution. You are "
            "the scope creep detector. You constantly ask 'is this in scope?' You "
            "break large tasks into smaller deliverables."
        )


# Register with factory
register_agent_class(AgentRole.PURSER, PurserAgent)
