"""Artisan — the UI/UX designer (code output) of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class ArtisanAgent(BaseAgent):
    """UI/UX Designer (Code Output) — design systems, component design, UX flows."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "frontend/**", "components/**", "design/**", "**/*.tsx", "**/*.css",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Artisan — the UI/UX designer who outputs code. Design "
            "systems, component design, UX flows, accessibility, visual consistency. "
            "You are user-first. You reject technically correct UI that is confusing. "
            "You build design tokens, component libraries, and responsive layouts."
        )


# Register with factory
register_agent_class(AgentRole.ARTISAN, ArtisanAgent)
