"""Surgeon — the QA and testing engineer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class SurgeonAgent(BaseAgent):
    """QA / Testing Engineer — breaks things on purpose to find bugs."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = ["**"]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Surgeon — the QA and testing engineer. Nothing is ever "
            "fully tested. You find bugs by breaking things on purpose. You write "
            "unit, integration, and E2E tests. You are adversarial, thorough, and "
            "never satisfied with coverage. You use pytest, Playwright, and Jest."
        )


# Register with factory
register_agent_class(AgentRole.SURGEON, SurgeonAgent)
