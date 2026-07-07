"""Captain routing — pick the handling path for each prompt (SHIP_PRD_V2 §7, §9).

Every prompt the Captain receives is sent down one of three paths:

- **Quick** — trivial / low-stakes, answered directly by the cheapest capable
  model.
- **Crew** — multi-part *build/make* engineering, decomposed to specialists.
- **Council** — research / analysis / high-stakes decisions, sent to the
  ensemble debate.

The user can force a path with a ``/quick``, ``/crew``, ``/council`` (or
``/auto``) prefix. Auto-classification is keyword + difficulty driven and always
reports *why* it chose a path (SHIP_PRD_V2 Open Decision 4).
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from straw_hats.config.settings import CouncilConfig, RoutingConfig
from straw_hats.features.cost import DifficultyClassifier, TaskDifficulty


class HandlingPath(str, Enum):
    QUICK = "quick"
    CREW = "crew"
    COUNCIL = "council"


# Force-mode prefixes → path (``/auto`` clears any force and re-classifies).
_FORCE_PREFIXES: dict[str, HandlingPath | None] = {
    "/quick": HandlingPath.QUICK,
    "/crew": HandlingPath.CREW,
    "/council": HandlingPath.COUNCIL,
    "/auto": None,
}

# Research / analysis / decision intent → Council.
_COUNCIL_INTENT = (
    "research", "analyze", "analyse", "compare", "evaluate", "assess",
    "decide", "should i", "should we", "which is better", "recommend",
    "pros and cons", "trade-off", "tradeoff", "is it safe", "best ",
    "best choice", "best option", "strategy", "worth it",
)
# Build / make engineering intent → Crew.
_CREW_INTENT = (
    "build", "implement", "refactor", "scaffold", "set up", "add a ",
    "add an ", "create a ", "create an ", "write tests", "write a test",
    "develop", "make me", "wire up", "integrate",
)


class RoutingDecision(BaseModel):
    """The Captain's routing choice for one prompt."""

    path: HandlingPath
    difficulty: TaskDifficulty
    reason: str
    forced: bool = False
    # For the Quick path: which model should answer. None for Crew/Council,
    # where participants are chosen downstream.
    target_model: str | None = None
    # The prompt with any force prefix stripped.
    prompt: str


def parse_force_prefix(prompt: str) -> tuple[HandlingPath | None, bool, str]:
    """Split a leading ``/quick|/crew|/council|/auto`` prefix off *prompt*.

    Returns ``(forced_path, was_prefixed, cleaned_prompt)``. ``forced_path`` is
    ``None`` for ``/auto`` or when no prefix is present; ``was_prefixed`` marks
    that an explicit force token (including ``/auto``) was seen.
    """
    stripped = prompt.lstrip()
    lowered = stripped.lower()
    for prefix, path in _FORCE_PREFIXES.items():
        if lowered == prefix or lowered.startswith(prefix + " "):
            cleaned = stripped[len(prefix):].lstrip()
            return path, True, cleaned
    return None, False, prompt


class CaptainRouter:
    """Classifies a prompt into a :class:`HandlingPath` with a stated reason."""

    def __init__(
        self,
        routing: RoutingConfig | None = None,
        council: CouncilConfig | None = None,
        difficulty_classifier: DifficultyClassifier | None = None,
        captain_model: str | None = None,
    ) -> None:
        self.routing = routing or RoutingConfig()
        self.council = council or CouncilConfig()
        self.difficulty = difficulty_classifier or DifficultyClassifier()
        self.captain_model = captain_model

    # -- model resolution --------------------------------------------------

    def resolve_quick_model(self, difficulty: TaskDifficulty) -> str | None:
        """Model for the Quick path: explicit quick_model, then difficulty map,
        then the Captain as a last resort."""
        if self.routing.quick_model:
            return self.routing.quick_model
        mapped = self.routing.difficulty_map.get(difficulty.value)
        if mapped:
            return mapped
        return self.captain_model

    # -- classification ----------------------------------------------------

    def route(self, prompt: str) -> RoutingDecision:
        """Return the :class:`RoutingDecision` for *prompt*."""
        forced_path, was_prefixed, cleaned = parse_force_prefix(prompt)
        difficulty = self.difficulty.classify(cleaned)

        # Explicit force wins (but /auto falls through to auto-classification).
        if forced_path is not None:
            target = (
                self.resolve_quick_model(difficulty)
                if forced_path is HandlingPath.QUICK
                else None
            )
            return RoutingDecision(
                path=forced_path,
                difficulty=difficulty,
                reason=f"Forced to {forced_path.value} by the user.",
                forced=True,
                target_model=target,
                prompt=cleaned,
            )

        text = cleaned.lower()
        keyword_council = any(sig in text for sig in _COUNCIL_INTENT)
        crew_intent = any(sig in text for sig in _CREW_INTENT)
        hard_or_critical = difficulty in (
            TaskDifficulty.CRITICAL,
            TaskDifficulty.HARD,
        )

        # Intent verbs decide the mode first: an explicit "research/analyze"
        # question is a Council; a "build/make" task is Crew even when it touches
        # a critical area (the security specialist handles that inside the crew).
        # Only when there's no clear build/analysis verb does raw difficulty
        # promote a prompt to a Council.
        if keyword_council and self.council.auto_trigger:
            path = HandlingPath.COUNCIL
            reason = (
                "Research/analysis/decision intent — convening a Council "
                f"(difficulty: {difficulty.value})."
            )
        elif crew_intent:
            path = HandlingPath.CREW
            reason = f"Build/make task — routing to the Crew ({difficulty.value})."
        elif hard_or_critical and self.council.auto_trigger:
            path = HandlingPath.COUNCIL
            reason = (
                f"High-stakes reasoning ({difficulty.value}) — convening a Council."
            )
        else:
            path = HandlingPath.QUICK
            reason = f"Low-stakes/single-step — Quick Path ({difficulty.value})."

        target = (
            self.resolve_quick_model(difficulty)
            if path is HandlingPath.QUICK
            else None
        )
        _ = was_prefixed  # /auto was explicit but changes nothing beyond stripping
        return RoutingDecision(
            path=path,
            difficulty=difficulty,
            reason=reason,
            forced=False,
            target_model=target,
            prompt=cleaned,
        )
