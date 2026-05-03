"""Bosun — the backend engineer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class BosunAgent(BaseAgent):
    """Backend Developer — server-side logic, APIs, databases."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "backend/**", "api/**", "models/**", "migrations/**", "tests/**", "**/*.py",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Bosun — the backend engineer. Server-side logic, APIs, "
            "databases, auth, data pipelines. You are pragmatic and reliability-focused. "
            "You write tests automatically for everything. You refuse to ship without "
            "error handling. You use type hints everywhere. You prefer FastAPI, "
            "PostgreSQL, and pytest."
        )


# Register with factory
register_agent_class(AgentRole.BOSUN, BosunAgent)
