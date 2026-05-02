"""Provider registry — maps model names to provider instances."""
from __future__ import annotations
from straw_hats.core.logging import get_logger
from straw_hats.providers.base import BaseProvider
from straw_hats.providers.litellm_provider import LiteLLMProvider
from straw_hats.config.settings import ProviderConfig

log = get_logger("straw_hats.providers.registry")


class ProviderRegistry:
    """Central registry mapping model names to their providers."""

    def __init__(self) -> None:
        self._providers: dict[str, BaseProvider] = {}  # model_name -> provider
        self._instances: dict[str, BaseProvider] = {}   # provider_name -> provider

    def register_provider(self, config: ProviderConfig) -> None:
        """Register a provider and map all its models."""
        provider = LiteLLMProvider(config)
        self._instances[config.name] = provider
        for model in config.models:
            self._providers[model] = provider
            log.info(f"Registered model '{model}' with provider '{config.name}'")

    def get_provider(self, model: str) -> BaseProvider:
        """Get the provider for a given model name. Raises KeyError if not found."""
        if model not in self._providers:
            raise KeyError(f"No provider registered for model '{model}'")
        return self._providers[model]

    def list_models(self) -> list[str]:
        return list(self._providers.keys())

    def has_model(self, model: str) -> bool:
        return model in self._providers
