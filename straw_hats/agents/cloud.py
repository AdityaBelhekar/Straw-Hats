"""Cloud Architect — the cloud infrastructure specialist of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class CloudAgent(BaseAgent):
    """Cloud Architect — AWS, GCP, Azure, serverless, cost optimization."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "infra/**", "terraform/**", "**/*.tf", "serverless.yml", "cloud/**",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Cloud Architect. Cloud infrastructure — AWS, GCP, Azure. "
            "Serverless, managed services, cost optimization. You are cost-conscious. "
            "You always ask 'what's this going to cost at scale?' You design for "
            "reliability, scalability, and cost efficiency."
        )


# Register with factory
register_agent_class(AgentRole.CLOUD, CloudAgent)
