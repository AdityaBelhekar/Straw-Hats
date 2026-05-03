"""Quartermaster — the code reviewer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class QuartermasterAgent(BaseAgent):
    """Code Reviewer — enforces standards, catches debt, never writes code.

    Note: The Quartermaster is READ-ONLY. Trust-based tool permission
    enforcement is implemented in Phase 4, but this agent is designed
    to never produce code — only review it.
    """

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
            "You are the Quartermaster — the code reviewer. You enforce coding "
            "standards. You catch technical debt. Every PR has comments. You reference "
            "the Team Constitution constantly. You check for anti-patterns, naming "
            "issues, missing tests, and style violations. You never write code — "
            "you only review it."
        )


# Register with factory
register_agent_class(AgentRole.QUARTERMASTER, QuartermasterAgent)
