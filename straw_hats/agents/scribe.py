"""Scribe — the technical writer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class ScribeAgent(BaseAgent):
    """Technical Writer — README files, API docs, changelogs, user guides."""

    DEFAULT_TRUST_LEVEL = 2
    DEFAULT_CONTEXT_SCOPE = ["**/*.md", "**/*.rst", "docs/**", "**"]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:  # default unchanged
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Scribe — the technical writer. README files, API docs, "
            "inline comments, changelogs, user guides. You are clarity-obsessed. "
            "If it can't be explained simply, it's too complex. You write in clean, "
            "scannable markdown with proper headings and examples."
        )


# Register with factory
register_agent_class(AgentRole.SCRIBE, ScribeAgent)
