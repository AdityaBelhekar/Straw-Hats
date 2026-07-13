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


class RoundScriptedProvider(BaseProvider):
    """Emits a different debate challenge per round (by call count).

    *challenges_by_round* is a list indexed by the debate round this model has
    reached; ``None`` means "no challenge this round". The last entry is reused
    if the debate runs longer than the script.
    """

    def __init__(self, model: str, challenges_by_round: list[str | None]) -> None:
        self.model = model
        self.script = challenges_by_round
        self._round = 0

    async def complete(self, request):
        system = request.messages[0].content
        if "anonymized reports" in system:  # matches both debate prompts
            idx = min(self._round, len(self.script) - 1)
            challenge = self.script[idx]
            self._round += 1
            body = (
                f"- {challenge} :: reason [confidence: 0.7]" if challenge else ""
            )
            yield CompletionChunk(
                delta=f"AGREEMENTS:\n- ok\nCHALLENGES:\n{body}\nREVISIONS:\n- none"
            )
        else:
            yield CompletionChunk(delta="SUMMARY: x\nRECOMMENDATION: y")

    async def test_connection(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return [self.model]


class TestDebateTuning:
    @pytest.mark.asyncio
    async def test_progressive_rounds_run_to_the_cap(self) -> None:
        # Persistent challenges every round → runs the full configured rounds.
        reg = registry_with({
            "m1": RoundScriptedProvider("m1", ["A claim"]),
            "m2": RoundScriptedProvider("m2", ["B claim"]),
        })
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(debate_rounds=2, early_stop_on_consensus=True),
        )
        debate = await engine.cross_examine(make_fanout(["m1", "m2"]))
        assert debate.num_rounds == 2
        assert debate.challenge_counts == [2, 2]
        assert not debate.converged

    @pytest.mark.asyncio
    async def test_later_round_uses_refinement_prompt(self) -> None:
        seen_systems: list[str] = []

        class Recorder(RoundScriptedProvider):
            async def complete(self, request):
                seen_systems.append(request.messages[0].content)
                async for chunk in super().complete(request):
                    yield chunk

        reg = registry_with({
            "m1": Recorder("m1", ["A claim"]),
            "m2": Recorder("m2", ["B claim"]),
        })
        engine = CouncilEngine(
            reg, captain_model="m1", council=CouncilConfig(debate_rounds=2)
        )
        await engine.cross_examine(make_fanout(["m1", "m2"]))
        debate_systems = [s for s in seen_systems if "anonymized reports" in s]
        # Round 1 uses the base prompt; round 2 uses the anti-sycophancy prompt.
        assert any("ANTI-SYCOPHANCY RULE" in s for s in debate_systems)

    @pytest.mark.asyncio
    async def test_sycophancy_flagged_when_consensus_collapses_under_pressure(self) -> None:
        # Round 1: both challenge. Round 2: both cave (quiet) → triggers a
        # verification round. Round 3: challenges resurface → sycophancy.
        reg = registry_with({
            "m1": RoundScriptedProvider("m1", ["A claim", None, "A claim"]),
            "m2": RoundScriptedProvider("m2", ["B claim", None, "B claim"]),
        })
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(
                debate_rounds=2, max_debate_rounds=3, anti_sycophancy=True
            ),
        )
        debate = await engine.cross_examine(make_fanout(["m1", "m2"]))
        assert debate.challenge_counts == [2, 0, 2]
        assert debate.sycophancy_flag is True
        assert debate.num_rounds == 3          # ran the extra verification round
        assert not debate.converged

    @pytest.mark.asyncio
    async def test_genuine_consensus_confirmed_by_verification(self) -> None:
        # Round 1: challenges. Round 2: quiet → verify. Round 3: still quiet →
        # genuine consensus, no flag.
        reg = registry_with({
            "m1": RoundScriptedProvider("m1", ["A claim", None, None]),
            "m2": RoundScriptedProvider("m2", ["B claim", None, None]),
        })
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(
                debate_rounds=2, max_debate_rounds=3, anti_sycophancy=True
            ),
        )
        debate = await engine.cross_examine(make_fanout(["m1", "m2"]))
        assert debate.challenge_counts == [2, 0, 0]
        assert debate.sycophancy_flag is False
        assert debate.converged

    @pytest.mark.asyncio
    async def test_anti_sycophancy_off_stops_on_first_quiet_round(self) -> None:
        reg = registry_with({
            "m1": RoundScriptedProvider("m1", ["A claim", None]),
            "m2": RoundScriptedProvider("m2", ["B claim", None]),
        })
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(debate_rounds=3, anti_sycophancy=False),
        )
        debate = await engine.cross_examine(make_fanout(["m1", "m2"]))
        assert debate.challenge_counts == [2, 0]
        assert debate.converged
        assert debate.num_rounds == 2          # no verification round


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
