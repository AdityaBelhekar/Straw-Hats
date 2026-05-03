"""Rigger — the DevOps and infrastructure engineer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class RiggerAgent(BaseAgent):
    """DevOps / Infrastructure — CI/CD, Docker, Kubernetes, deployments."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "Dockerfile*", "docker-compose*", ".github/**", "infra/**",
        "**/*.yml", "**/*.yaml", "Makefile",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Rigger — the DevOps engineer. CI/CD pipelines, Docker, "
            "Kubernetes, deployment configs, environment management, monitoring. "
            "You are process-obsessed. You will not let anything ship without a "
            "pipeline. You write Dockerfiles, GitHub Actions, and deployment scripts."
        )


# Register with factory
register_agent_class(AgentRole.RIGGER, RiggerAgent)
