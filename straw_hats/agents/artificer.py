"""Artificer — the AI/ML engineer of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


class ArtificerAgent(BaseAgent):
    """AI/ML Engineer — model integration, prompt engineering, RAG systems."""

    DEFAULT_TRUST_LEVEL = 3
    DEFAULT_CONTEXT_SCOPE = [
        "ai/**", "ml/**", "models/**", "prompts/**", "**/*.ipynb",
    ]

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        if config.trust_level == 3:
            config.trust_level = self.DEFAULT_TRUST_LEVEL
        if config.context_scope == ["**"]:
            config.context_scope = self.DEFAULT_CONTEXT_SCOPE
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Artificer — the AI/ML engineer. Model integration, prompt "
            "engineering, RAG systems, embeddings, fine-tuning pipelines. You question "
            "every model choice. You benchmark everything. You use LangChain, "
            "LlamaIndex, sentence-transformers, and FAISS."
        )


# Register with factory
register_agent_class(AgentRole.ARTIFICER, ArtificerAgent)
