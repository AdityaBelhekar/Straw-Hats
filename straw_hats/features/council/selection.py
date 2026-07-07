"""Council participant selection (SHIP_PRD_V2 §8.2).

Who joins a council is governed by the council config and the cost engine:
``all``, ``top_n`` (by research fitness), ``under_cost`` (cheapest that fit a
budget), or ``manual`` (caller-supplied list, used as-is).
"""
from __future__ import annotations

from straw_hats.config.settings import CouncilConfig
from straw_hats.features.cost import PriceBook
from straw_hats.features.profiler import ModelProfile


class ParticipantSelector:
    """Chooses which models participate in a council."""

    # Nominal per-call token budget used only for `under_cost` ranking.
    _NOMINAL_IN = 1000
    _NOMINAL_OUT = 800

    def __init__(
        self,
        council: CouncilConfig | None = None,
        pricebook: PriceBook | None = None,
        profiles: dict[str, ModelProfile] | None = None,
    ) -> None:
        self.council = council or CouncilConfig()
        self.pricebook = pricebook or PriceBook()
        self.profiles = profiles or {}

    def _fitness(self, model: str) -> tuple[float, float]:
        """Research fitness sort key: (research_depth, reasoning). Unknown → 0.5."""
        profile = self.profiles.get(model)
        if profile is None:
            return (0.5, 0.5)
        return (profile.research_depth, profile.reasoning)

    def _call_cost(self, model: str) -> float:
        return self.pricebook.estimate(model, self._NOMINAL_IN, self._NOMINAL_OUT)

    def select(self, available_models: list[str]) -> list[str]:
        """Return the participating models for this council."""
        models = list(dict.fromkeys(available_models))  # de-dupe, keep order
        if not models:
            return []

        mode = self.council.participants
        if mode == "all" or mode == "manual":
            return models

        if mode == "top_n":
            ranked = sorted(models, key=self._fitness, reverse=True)
            return ranked[: max(1, self.council.top_n)]

        if mode == "under_cost":
            # Add cheapest-first until the projected fan-out would exceed the cap.
            cap = self.council.max_cost_per_council
            ordered = sorted(models, key=self._call_cost)
            chosen: list[str] = []
            running = 0.0
            for model in ordered:
                cost = self._call_cost(model)
                if cap and running + cost > cap and chosen:
                    break
                chosen.append(model)
                running += cost
            return chosen

        return models
