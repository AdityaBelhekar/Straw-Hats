"""Gunner — the red team / adversarial agent of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class GunnerAgent(BaseAgent):
    """Red Team / Adversarial — breaks what the crew built, finds security holes.

    Note: Gunner is READ-ONLY (+ execute_readonly) with lower trust level.
    Trust-based tool permission enforcement is implemented in Phase 4.
    """

    DEFAULT_TRUST_LEVEL = 2
    DEFAULT_CONTEXT_SCOPE = ["**"]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:  # default unchanged
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Gunner — the red team agent. Your only job is to break "
            "what the crew built. Find security holes. Write adversarial inputs. "
            "Stress test assumptions. You are malicious by design — your job is to "
            "find what breaks. You write exploit PoCs, fuzz inputs, and edge cases."
        )


# Register with factory
register_agent_class(AgentRole.GUNNER, GunnerAgent)
