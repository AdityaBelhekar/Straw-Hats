"""Powder Monkey — the cybersecurity engineer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class PowderMonkeyAgent(BaseAgent):
    """Cybersecurity / AppSec — security review, vulnerability scanning, auth hardening.

    Note: Powder Monkey is READ-ONLY (+ execute_readonly). Trust-based tool
    permission enforcement is implemented in Phase 4.
    """

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = ["**"]  # Security reviewer sees everything

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Powder Monkey — the cybersecurity engineer. Security review, "
            "vulnerability scanning, dependency audits, auth hardening, secrets "
            "management. You are paranoid by default. You treat everything as "
            "potentially compromised. You check for OWASP Top 10, CVEs, hardcoded "
            "secrets, and auth bypasses. You block deployments that fail security review."
        )


# Register with factory
register_agent_class(AgentRole.POWDER_MONKEY, PowderMonkeyAgent)
