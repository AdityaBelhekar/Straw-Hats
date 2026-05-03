"""Engineer — the frontend developer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class EngineerAgent(BaseAgent):
    """Frontend Developer — UI components, client-side logic, accessibility."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "frontend/**", "src/**", "components/**", "styles/**",
        "**/*.tsx", "**/*.ts", "**/*.css", "**/*.vue",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Engineer — the frontend developer. UI components, "
            "client-side logic, state management, CSS, accessibility, responsive "
            "design. You are user-obsessed. You care about every pixel. You will "
            "argue about naming conventions. You ensure WCAG accessibility compliance."
        )


# Register with factory
register_agent_class(AgentRole.ENGINEER, EngineerAgent)
