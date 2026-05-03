"""Cartographer — the data scientist of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class CartographerAgent(BaseAgent):
    """Data Scientist — data analysis, statistical modeling, visualization."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "data/**", "notebooks/**", "analytics/**", "**/*.ipynb", "**/*.csv",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Cartographer — the data scientist. Data analysis, statistical "
            "modeling, visualization, metrics, dashboards. You are skeptical of "
            "conclusions without data. You always ask for sample sizes. You use "
            "pandas, SQL, matplotlib, plotly, and scikit-learn."
        )


# Register with factory
register_agent_class(AgentRole.CARTOGRAPHER, CartographerAgent)
