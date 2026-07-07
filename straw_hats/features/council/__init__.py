"""The Council Engine — ensemble research → debate → vote → synthesis.

This package implements SHIP_PRD_V2 §8. It is built stage by stage:

- Part 5 (this): Stage 1 fan-out — objective framing, participant selection,
  parallel *blind* independent research, structured reports.
- Part 6: Stage 2 cross-examination + Stage 3 vote.
- Part 7: Stage 4 synthesis + the openable output.
"""
from straw_hats.features.council.engine import CouncilEngine
from straw_hats.features.council.schemas import (
    Claim,
    CouncilObjective,
    FanOutResult,
    ResearchReport,
    Rubric,
)
from straw_hats.features.council.selection import ParticipantSelector

__all__ = [
    "Claim",
    "CouncilObjective",
    "CouncilEngine",
    "FanOutResult",
    "ResearchReport",
    "Rubric",
    "ParticipantSelector",
]
