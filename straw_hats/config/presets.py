"""Legendary Crew presets — pre-built crew configurations."""
from __future__ import annotations
from pydantic import BaseModel
from straw_hats.core.agent import AgentRole

class CrewPreset(BaseModel):
    name: str
    description: str
    emoji: str
    roles: list[AgentRole]
    priority: str  # e.g. "Speed > Quality"
    shore_leave: bool = True
    mutiny_enabled: bool = True
    mutiny_mode: str = "enabled"  # enabled | suppressed | full_voting

BUILTIN_PRESETS: dict[str, CrewPreset] = {
    "startup": CrewPreset(
        name="The Startup Crew", emoji="⚡",
        description="Fast, scrappy, ships at all costs. Minimal review, maximum velocity.",
        roles=[AgentRole.CAPTAIN, AgentRole.CARPENTER, AgentRole.BOSUN, AgentRole.RIGGER],
        priority="Speed > Quality", shore_leave=False,
        mutiny_enabled=False, mutiny_mode="suppressed",
    ),
    "enterprise": CrewPreset(
        name="The Enterprise Crew", emoji="🏰",
        description="Process-heavy, security-conscious, documentation-first.",
        roles=[AgentRole.CAPTAIN, AgentRole.NAVIGATOR, AgentRole.BOSUN, AgentRole.ENGINEER,
               AgentRole.RIGGER, AgentRole.POWDER_MONKEY, AgentRole.SURGEON, AgentRole.SCRIBE,
               AgentRole.PURSER, AgentRole.QUARTERMASTER],
        priority="Quality > Compliance > Speed", shore_leave=True,
        mutiny_enabled=True, mutiny_mode="full_voting",
    ),
    "research": CrewPreset(
        name="The Research Crew", emoji="🔬",
        description="Thinks before building. Documents everything. Benchmarks first.",
        roles=[AgentRole.CAPTAIN, AgentRole.NAVIGATOR, AgentRole.ARTIFICER,
               AgentRole.CARTOGRAPHER, AgentRole.SCRIBE],
        priority="Correctness > Documentation > Speed",
    ),
    "security": CrewPreset(
        name="The Security Crew", emoji="🛡",
        description="Paranoid. Everything gets audited. Nothing ships without review.",
        roles=[AgentRole.CAPTAIN, AgentRole.NAVIGATOR, AgentRole.BOSUN,
               AgentRole.POWDER_MONKEY, AgentRole.GUNNER, AgentRole.SURGEON],
        priority="Security > Correctness > Speed",
    ),
    "data": CrewPreset(
        name="The Data Crew", emoji="📊",
        description="For data engineering, ML pipelines, and analytics work.",
        roles=[AgentRole.CAPTAIN, AgentRole.ALCHEMIST, AgentRole.CARTOGRAPHER,
               AgentRole.ARTIFICER, AgentRole.SCRIBE],
        priority="Data quality > Reproducibility > Speed",
    ),
    "fullstack-web": CrewPreset(
        name="The Full-Stack Web Crew", emoji="🌐",
        description="For web applications — frontend, backend, infra, and design.",
        roles=[AgentRole.CAPTAIN, AgentRole.NAVIGATOR, AgentRole.BOSUN, AgentRole.ENGINEER,
               AgentRole.ARTISAN, AgentRole.RIGGER, AgentRole.SURGEON, AgentRole.LOOKOUT],
        priority="User experience > Reliability > Speed",
    ),
    "solo": CrewPreset(
        name="The Solo Hacker", emoji="🏴‍☠️",
        description="Single agent. For when you just want a capable assistant.",
        roles=[AgentRole.CAPTAIN],
        priority="User-defined", shore_leave=False, mutiny_enabled=False,
    ),
}

def get_preset(name: str) -> CrewPreset | None:
    return BUILTIN_PRESETS.get(name)

def list_presets() -> list[CrewPreset]:
    return list(BUILTIN_PRESETS.values())
