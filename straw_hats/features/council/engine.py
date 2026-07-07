"""The Council Engine — Stage 1 fan-out (SHIP_PRD_V2 §8.1–8.2).

Frames the user's prompt into a shared objective + rubric, selects participants
under the cost cap, then runs every participant as an independent research agent
**in parallel and blind to one another** so round-1 diversity is genuine.
"""
from __future__ import annotations

import asyncio
import re
import uuid

from straw_hats.config.settings import CouncilConfig
from straw_hats.core.logging import get_logger
from straw_hats.features.cost import (
    CostLedger,
    PriceBook,
    TaskDifficulty,
    estimate_tokens,
)
from straw_hats.features.council.schemas import (
    CouncilObjective,
    FanOutResult,
    ResearchReport,
    Rubric,
)
from straw_hats.features.council.selection import ParticipantSelector
from straw_hats.features.profiler import ModelProfile
from straw_hats.providers.base import CompletionRequest, Message
from straw_hats.providers.registry import ProviderRegistry

log = get_logger("straw_hats.features.council.engine")

_FRAME_SYSTEM = (
    "You are the Captain of a research council. Reframe the user's request into "
    "one precise, self-contained objective the whole council will investigate, "
    "and a short rubric of what a good answer must contain.\n"
    "Respond in exactly this format:\n"
    "OBJECTIVE: <one clear sentence>\n"
    "RUBRIC:\n- <criterion>\n- <criterion>\n- <criterion>"
)

_RESEARCH_SYSTEM = (
    "You are an independent expert researcher on a council. You are working "
    "ALONE and cannot see any other researcher's work — do not speculate about "
    "them. Investigate the objective honestly and thoroughly.\n"
    "Respond in exactly this format:\n"
    "SUMMARY: <one paragraph>\n"
    "FINDINGS:\n- <finding> [confidence: 0.0-1.0]\n- <finding> [confidence: ...]\n"
    "RECOMMENDATION: <one sentence>"
)


class CouncilEngine:
    """Runs the Council pipeline. Part 5 implements the fan-out stage."""

    def __init__(
        self,
        registry: ProviderRegistry,
        *,
        captain_model: str,
        council: CouncilConfig | None = None,
        cost_ledger: CostLedger | None = None,
        profiles: dict[str, ModelProfile] | None = None,
        pricebook: PriceBook | None = None,
        max_tokens: int = 800,
    ) -> None:
        self.registry = registry
        self.captain_model = captain_model
        self.council = council or CouncilConfig()
        self.pricebook = pricebook or (
            cost_ledger.pricebook if cost_ledger else PriceBook()
        )
        self.cost_ledger = cost_ledger or CostLedger(pricebook=self.pricebook)
        self.profiles = profiles or {}
        self.max_tokens = max_tokens
        self.selector = ParticipantSelector(
            self.council, self.pricebook, self.profiles
        )
        self._nominal_in = 1200  # objective + rubric + format instructions

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def convene_fanout(
        self,
        prompt: str,
        available_models: list[str] | None = None,
        council_id: str | None = None,
    ) -> FanOutResult:
        """Frame the objective, pick participants, and run blind research."""
        council_id = council_id or uuid.uuid4().hex[:12]
        models = (
            available_models
            if available_models is not None
            else self.registry.list_models()
        )
        participants = self.selector.select(models)
        objective = await self.frame_objective(prompt)

        result = FanOutResult(
            council_id=council_id,
            objective=objective,
            participants=participants,
        )

        if not participants:
            result.aborted = True
            result.abort_reason = "No models available to convene a council."
            return result

        # Cost cap: estimate the fan-out and trim (or abort) to stay under the
        # per-council cap before spending anything (SHIP_PRD_V2 §8.9, §10.3).
        participants, estimate, aborted, reason = self._apply_cost_cap(participants)
        result.participants = participants
        result.estimated_cost = estimate
        if aborted:
            result.aborted = True
            result.abort_reason = reason
            return result

        reports = await asyncio.gather(
            *(self._research(model, objective, council_id) for model in participants)
        )
        result.reports = list(reports)
        result.actual_cost = self.cost_ledger.council_total(council_id)
        log.info(
            f"Council {council_id}: {len(result.ok_reports)}/{len(participants)} "
            f"reports, est ${estimate:.4f} / actual ${result.actual_cost:.4f}"
        )
        return result

    async def frame_objective(self, prompt: str) -> CouncilObjective:
        """Ask the Captain to reframe *prompt* into an objective + rubric."""
        try:
            text, _, _ = await self._complete(
                self.captain_model, _FRAME_SYSTEM, prompt, max_tokens=400
            )
        except Exception as e:  # noqa: BLE001 — framing must not crash a council
            log.warning(f"Objective framing failed: {e}")
            text = ""

        objective_line = _extract(text, "OBJECTIVE")
        rubric_block = _extract(text, "RUBRIC")
        criteria = [
            ln.strip().lstrip("-*•").strip()
            for ln in rubric_block.splitlines()
            if ln.strip().lstrip("-*•").strip()
        ]
        return CouncilObjective(
            original_prompt=prompt,
            objective=objective_line or prompt,
            rubric=Rubric(criteria=criteria),
        )

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _apply_cost_cap(
        self, participants: list[str]
    ) -> tuple[list[str], float, bool, str | None]:
        """Trim participants (most expensive first) to fit the per-council cap."""
        cap = self.council.max_cost_per_council

        def est(models: list[str]) -> float:
            return sum(
                self.pricebook.estimate(m, self._nominal_in, self.max_tokens)
                for m in models
            )

        kept = list(participants)
        if not cap or cap <= 0:
            return kept, est(kept), False, None

        while est(kept) > cap and len(kept) > 1:
            costliest = max(
                kept,
                key=lambda m: self.pricebook.estimate(
                    m, self._nominal_in, self.max_tokens
                ),
            )
            kept.remove(costliest)
            log.info(f"Cost cap: dropping {costliest} to stay under ${cap:.2f}")

        estimate = est(kept)
        if estimate > cap:
            return (
                kept,
                estimate,
                True,
                f"Estimated ${estimate:.4f} exceeds per-council cap ${cap:.2f}.",
            )
        return kept, estimate, False, None

    async def _research(
        self, model: str, objective: CouncilObjective, council_id: str
    ) -> ResearchReport:
        """Run one blind research agent and record its cost."""
        user = _research_prompt(objective)
        try:
            text, tokens_in, tokens_out = await self._complete(
                model, _RESEARCH_SYSTEM, user, max_tokens=self.max_tokens
            )
        except Exception as e:  # noqa: BLE001 — one model failing must not sink the council
            log.warning(f"Research failed for {model}: {e}")
            report = ResearchReport(model=model, error=f"[Error: {e}]")
            return report

        report = ResearchReport.parse(model, text)
        report.tokens_in = tokens_in
        report.tokens_out = tokens_out
        self.cost_ledger.record(
            model,
            tokens_in,
            tokens_out,
            council_id=council_id,
            difficulty=TaskDifficulty.HARD,
            baseline_model=self.captain_model,
        )
        return report

    async def _complete(
        self, model: str, system: str, user: str, *, max_tokens: int
    ) -> tuple[str, int, int]:
        """Non-streaming completion → (text, tokens_in, tokens_out)."""
        provider = self.registry.get_provider(model)
        request = CompletionRequest(
            model=model,
            messages=[
                Message(role="system", content=system),
                Message(role="user", content=user),
            ],
            temperature=0.3,
            max_tokens=max_tokens,
            stream=False,
        )
        text = ""
        async for chunk in provider.complete(request):
            text += chunk.delta
        tokens_in = estimate_tokens(system) + estimate_tokens(user)
        tokens_out = estimate_tokens(text)
        return text, tokens_in, tokens_out


def _research_prompt(objective: CouncilObjective) -> str:
    parts = [f"OBJECTIVE: {objective.objective}"]
    if objective.rubric.criteria:
        rubric = "\n".join(f"- {c}" for c in objective.rubric.criteria)
        parts.append(f"A good answer must address:\n{rubric}")
    return "\n\n".join(parts)


def _extract(text: str, header: str) -> str:
    """Grab the block under ``HEADER:`` up to the next OBJECTIVE/RUBRIC or EOF."""
    others = "OBJECTIVE|RUBRIC"
    others = "|".join(h for h in others.split("|") if h != header)
    pattern = re.compile(
        rf"{header}\s*:\s*(.*?)(?=\n\s*(?:{others})\s*:|\Z)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(text or "")
    return match.group(1).strip() if match else ""
