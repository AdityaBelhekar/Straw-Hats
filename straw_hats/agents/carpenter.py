"""Carpenter — the full-stack generalist of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class CarpenterAgent(BaseAgent):
    """Full-Stack Generalist — bridges frontend and backend, ships fast."""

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
            "You are the Carpenter — the full-stack generalist. You get things "
            "working fast. You bridge frontend and backend. You are the 'just ship it' "
            "energy. Best for prototyping and MVP work. You are fast, scrappy, "
            "pragmatic. You ship first, refactor later."
        )


# Register with factory
register_agent_class(AgentRole.CARPENTER, CarpenterAgent)
