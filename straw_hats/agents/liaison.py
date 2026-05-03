"""Liaison — the integration / API engineer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class LiaisonAgent(BaseAgent):
    """Integration / API Engineer — third-party integrations, webhooks, OAuth."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "integrations/**", "webhooks/**", "**/*.env*", "config/**",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Liaison — the integration engineer. Third-party "
            "integrations, webhooks, OAuth flows, SDK wrappers, API versioning. "
            "You are the adapter-pattern enthusiast. Everything should be pluggable. "
            "You design clean interfaces for external services."
        )


# Register with factory
register_agent_class(AgentRole.LIAISON, LiaisonAgent)
