"""Crew Mode — specialist agents collaborate on a build/make task (§7.2, §12).

The Captain decomposes the mission into sub-tasks assigned to specialist roles,
each runs on a fit/cost-chosen model, tasks execute in dependency order, and a
task can escalate a decision to a Council.
"""
from straw_hats.features.crew.engine import CrewEngine
from straw_hats.features.crew.schemas import (
    CrewResult,
    CrewTask,
    TaskStatus,
)

__all__ = ["CrewEngine", "CrewResult", "CrewTask", "TaskStatus"]
