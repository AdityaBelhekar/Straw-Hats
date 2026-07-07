"""Tests for the Council Engine — Stage 2 debate + Stage 3 vote (§8.3–8.4)."""
from __future__ import annotations

import pytest

from straw_hats.config.settings import CouncilConfig
from straw_hats.features.cost import CostLedger
from straw_hats.features.council import (
    CouncilEngine,
    CouncilObjective,
    ContestedPoint,
    DebateResult,
    FanOutResult,
    ResearchReport,
    Stance,
)
from straw_hats.features.profiler import ModelProfile
from straw_hats.providers.base import BaseProvider, CompletionChunk
from straw_hats.providers.registry import ProviderRegistry


class ScriptedProvider(BaseProvider):
    """A provider whose debate challenge and vote stance are configurable."""

    def __init__(
        self,
        model: str,
        *,
        challenge: str | None = "Postgres scales poorly",
        vote: str = "agree",
    ) -> None:
        self.model = model
        self.challenge = challenge
        self.vote = vote

    async def complete(self, request):
        system = request.messages[0].content
        if "reviewing anonymized reports" in system:
            challenges = (
                f"- {self.challenge} :: not in practice [confidence: 0.7]"
                if self.challenge
                else ""
            )
            yield CompletionChunk(
                delta=(
                    "AGREEMENTS:\n- objective is clear\n"
                    f"CHALLENGES:\n{challenges}\n"
                    "REVISIONS:\n- none"
                )
            )
        elif "voting on a single contested claim" in system:
            yield CompletionChunk(
                delta=(
                    f"VOTE: {self.vote.upper()}\n"
                    "RATIONALE: because reasons\n"
                    "CONFIDENCE: 0.8"
                )
            )
        else:
            yield CompletionChunk(delta="SUMMARY: x\nRECOMMENDATION: y")

    async def test_connection(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return [self.model]


def registry_with(providers: dict[str, ScriptedProvider]) -> ProviderRegistry:
    reg = ProviderRegistry()
    for model, prov in providers.items():
        reg._instances[model] = prov
        reg._providers[model] = prov
    return reg


def make_fanout(models: list[str]) -> FanOutResult:
    return FanOutResult(
        council_id="c1",
        objective=CouncilObjective(original_prompt="p", objective="pick a database"),
        participants=list(models),
        reports=[
            ResearchReport(model=m, summary=f"{m} view", recommendation="use pg")
            for m in models
        ],
    )


# ---------------------------------------------------------------------------
# Stage 2 — cross-examination
# ---------------------------------------------------------------------------

class TestCrossExamine:
    @pytest.mark.asyncio
    async def test_extracts_contested_points(self) -> None:
        reg = registry_with({
            "m1": ScriptedProvider("m1", challenge="Postgres scales poorly"),
            "m2": ScriptedProvider("m2", challenge="Mongo loses data"),
        })
        engine = CouncilEngine(reg, captain_model="m1", council=CouncilConfig())
        debate = await engine.cross_examine(make_fanout(["m1", "m2"]))
        statements = {p.statement for p in debate.contested_points}
        assert statements == {"Postgres scales poorly", "Mongo loses data"}
        assert debate.num_rounds == 1

    @pytest.mark.asyncio
    async def test_near_duplicate_challenges_deduped(self) -> None:
        # Same claim, trivially reworded — should collapse to one contested point.
        reg = registry_with({
            "m1": ScriptedProvider("m1", challenge="Postgres scales poorly"),
            "m2": ScriptedProvider("m2", challenge="postgres scales poorly indeed"),
        })
        engine = CouncilEngine(reg, captain_model="m1", council=CouncilConfig())
        debate = await engine.cross_examine(make_fanout(["m1", "m2"]))
        assert len(debate.contested_points) == 1
        assert set(debate.contested_points[0].challengers) == {"m1", "m2"}

    @pytest.mark.asyncio
    async def test_early_stop_on_consensus(self) -> None:
        reg = registry_with({
            "m1": ScriptedProvider("m1", challenge=None),
            "m2": ScriptedProvider("m2", challenge=None),
        })
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(debate_rounds=3, early_stop_on_consensus=True),
        )
        debate = await engine.cross_examine(make_fanout(["m1", "m2"]))
        assert debate.converged
        assert debate.num_rounds == 1          # stopped after the first quiet round
        assert debate.contested_points == []

    @pytest.mark.asyncio
    async def test_single_report_has_no_debate(self) -> None:
        reg = registry_with({"m1": ScriptedProvider("m1")})
        engine = CouncilEngine(reg, captain_model="m1", council=CouncilConfig())
        debate = await engine.cross_examine(make_fanout(["m1"]))
        assert debate.converged
        assert debate.num_rounds == 0

    @pytest.mark.asyncio
    async def test_zero_rounds_skips_debate(self) -> None:
        reg = registry_with({
            "m1": ScriptedProvider("m1"), "m2": ScriptedProvider("m2"),
        })
        engine = CouncilEngine(
            reg, captain_model="m1", council=CouncilConfig(debate_rounds=0)
        )
        debate = await engine.cross_examine(make_fanout(["m1", "m2"]))
        assert debate.num_rounds == 0
        assert debate.contested_points == []


# ---------------------------------------------------------------------------
# Stage 3 — voting
# ---------------------------------------------------------------------------

class TestVote:
    def _debate(self) -> DebateResult:
        return DebateResult(
            council_id="c1",
            contested_points=[ContestedPoint(statement="Postgres scales poorly")],
        )

    @pytest.mark.asyncio
    async def test_equal_weighting_consensus(self) -> None:
        reg = registry_with({
            "m1": ScriptedProvider("m1", vote="agree"),
            "m2": ScriptedProvider("m2", vote="agree"),
            "m3": ScriptedProvider("m3", vote="disagree"),
        })
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(vote_weighting="equal"),
        )
        result = await engine.vote(make_fanout(["m1", "m2", "m3"]), self._debate())
        outcome = result.outcomes[0]
        assert outcome.consensus is Stance.AGREE
        assert outcome.agree_count == 2 and outcome.disagree_count == 1
        assert outcome.dissent == ["m3"]

    @pytest.mark.asyncio
    async def test_capability_weighting_flips_outcome(self) -> None:
        # Two weak models agree; one strong model disagrees. Equal → AGREE,
        # capability → DISAGREE.
        reg = registry_with({
            "weak1": ScriptedProvider("weak1", vote="agree"),
            "weak2": ScriptedProvider("weak2", vote="agree"),
            "strong": ScriptedProvider("strong", vote="disagree"),
        })
        profiles = {
            "weak1": ModelProfile(model="weak1", reasoning=0.2),
            "weak2": ModelProfile(model="weak2", reasoning=0.2),
            "strong": ModelProfile(model="strong", reasoning=0.99),
        }
        engine = CouncilEngine(
            reg, captain_model="strong",
            council=CouncilConfig(vote_weighting="capability"),
            profiles=profiles,
        )
        fanout = make_fanout(["weak1", "weak2", "strong"])
        outcome = (await engine.vote(fanout, self._debate())).outcomes[0]
        assert outcome.consensus is Stance.DISAGREE
        # Equal-weight tally is still recorded for transparency.
        assert outcome.agree_count == 2 and outcome.disagree_count == 1
        assert outcome.disagree_weight > outcome.agree_weight

    @pytest.mark.asyncio
    async def test_vote_records_cost(self) -> None:
        reg = registry_with({
            "m1": ScriptedProvider("m1"), "m2": ScriptedProvider("m2"),
        })
        ledger = CostLedger()
        engine = CouncilEngine(reg, captain_model="m1", cost_ledger=ledger)
        await engine.vote(make_fanout(["m1", "m2"]), self._debate())
        assert ledger.council_total("c1") > 0
