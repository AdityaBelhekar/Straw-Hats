"""Crew Scaling — dynamic role consolidation based on available models."""
from __future__ import annotations
from pydantic import BaseModel, Field
from straw_hats.core.agent import AgentRole
from straw_hats.features.profiler import ModelProfile
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.core.crew_scaling")

class CrewAssignment(BaseModel):
    """Maps each role to a model name."""
    assignments: dict[str, str] = Field(default_factory=dict)  # role -> model
    mode: str = "solo"  # solo | first_mate | small_crew | standard | full

class CrewScaler:
    """Determines optimal crew configuration based on available models."""

    # Scaling tiers from PRD Section 6
    SOLO_ROLES = [AgentRole.CAPTAIN]

    FIRST_MATE = {
        "strong": [AgentRole.CAPTAIN, AgentRole.NAVIGATOR, AgentRole.QUARTERMASTER, AgentRole.SCRIBE],
        "fast": [AgentRole.BOSUN, AgentRole.ENGINEER, AgentRole.SURGEON, AgentRole.RIGGER],
    }

    SMALL_CREW = {
        "strongest": [AgentRole.CAPTAIN, AgentRole.NAVIGATOR, AgentRole.PURSER],
        "mid": [AgentRole.BOSUN, AgentRole.ENGINEER, AgentRole.CARPENTER, AgentRole.SURGEON],
        "fastest": [AgentRole.RIGGER, AgentRole.SCRIBE, AgentRole.LOOKOUT],
    }

    def scale(self, models: list[str], profiles: dict[str, ModelProfile]) -> CrewAssignment:
        """Given available models + profiles, return optimal role assignments."""
        n = len(models)
        if n == 0:
            return CrewAssignment(mode="port")

        # Sort models by reasoning score (strongest first)
        sorted_models = sorted(
            models,
            key=lambda m: profiles.get(m, ModelProfile(model=m)).reasoning,
            reverse=True,
        )

        if n == 1:
            return self._solo(sorted_models[0])
        elif n == 2:
            return self._first_mate(sorted_models)
        elif n <= 4:
            return self._small_crew(sorted_models)
        elif n <= 7:
            return self._standard(sorted_models, profiles)
        else:
            return self._full(sorted_models, profiles)

    def _solo(self, model: str) -> CrewAssignment:
        """1 model → Captain handles everything."""
        assignments = {role.value: model for role in AgentRole}
        return CrewAssignment(assignments=assignments, mode="solo")

    def _first_mate(self, models: list[str]) -> CrewAssignment:
        """2 models → strong/fast split."""
        assignments = {}
        for role in self.FIRST_MATE["strong"]:
            assignments[role.value] = models[0]
        for role in self.FIRST_MATE["fast"]:
            assignments[role.value] = models[1]
        return CrewAssignment(assignments=assignments, mode="first_mate")

    def _small_crew(self, models: list[str]) -> CrewAssignment:
        """3-4 models → 3-way split."""
        assignments = {}
        groups = list(self.SMALL_CREW.values())
        for i, group in enumerate(groups):
            model = models[min(i, len(models) - 1)]
            for role in group:
                assignments[role.value] = model
        return CrewAssignment(assignments=assignments, mode="small_crew")

    def _standard(self, models: list[str], profiles: dict[str, ModelProfile]) -> CrewAssignment:
        """5-7 models → each model gets 2-4 roles."""
        all_roles = list(AgentRole)
        assignments = {}
        roles_per_model = max(1, len(all_roles) // len(models))
        for i, role in enumerate(all_roles):
            model_idx = min(i // roles_per_model, len(models) - 1)
            assignments[role.value] = models[model_idx]
        return CrewAssignment(assignments=assignments, mode="standard")

    def _full(self, models: list[str], profiles: dict[str, ModelProfile]) -> CrewAssignment:
        """8+ models → near 1:1 assignment."""
        all_roles = list(AgentRole)
        assignments = {}
        for i, role in enumerate(all_roles):
            assignments[role.value] = models[i % len(models)]
        return CrewAssignment(assignments=assignments, mode="full")