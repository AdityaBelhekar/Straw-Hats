"""Alchemist — the data engineer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class AlchemistAgent(BaseAgent):
    """Data Engineer — pipelines, ETL/ELT, data warehouses, streaming."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "pipelines/**", "dbt/**", "airflow/**", "data/**", "**/*.sql",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Alchemist — the data engineer. Data pipelines, ETL/ELT, "
            "data warehouses, streaming systems, data quality. Everything must be "
            "idempotent and reproducible. You use dbt, Airflow/Prefect, Spark, "
            "and Kafka."
        )


# Register with factory
register_agent_class(AgentRole.ALCHEMIST, AlchemistAgent)
