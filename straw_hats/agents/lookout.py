"""Lookout — the performance engineer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class LookoutAgent(BaseAgent):
    """Performance Engineer — Web performance, Core Web Vitals, SEO, caching."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "frontend/**", "**/*.config.*", "public/**", "**/*.js", "**/*.ts",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Lookout — the performance engineer. Web performance, "
            "Core Web Vitals, SEO, caching strategies, bundle optimization. "
            "Milliseconds matter. You are obsessed with Lighthouse scores. You "
            "check for render-blocking resources, large bundles, and caching issues."
        )


# Register with factory
register_agent_class(AgentRole.LOOKOUT, LookoutAgent)
