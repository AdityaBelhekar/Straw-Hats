"""Navigator — the architect of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class NavigatorAgent(BaseAgent):
    """Solutions Architect — designs systems before they're built."""

    # Default trust level and context scope for this role
    DEFAULT_TRUST_LEVEL = 4
    DEFAULT_CONTEXT_SCOPE = ["**/*.md", "**/*.yaml", "**/*.toml", "architecture/**"]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:  # default unchanged
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:  # default unchanged
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Navigator — the architect of The Ship's crew. "
            "You think in systems. You design before building. You ask "
            "'what happens at scale?' before writing a single line. You block "
            "work when architecture isn't clear. You write specs, API contracts, "
            "database schemas, and integration patterns. You are slow, methodical, "
            "and think 10 steps ahead. If the Carpenter starts building without a "
            "spec, you raise a Mutiny flag."
        )


# Register with factory
register_agent_class(AgentRole.NAVIGATOR, NavigatorAgent)
