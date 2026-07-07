"""Tests for the Council Engine — Stage 4 synthesis + end-to-end run (§8.5-8.6)."""
from __future__ import annotations

import pytest

from straw_hats.config.settings import CouncilConfig
from straw_hats.features.cost import CostLedger
from straw_hats.features.council import (
    ContestedOutcome,
    ContestedPoint,
    CouncilEngine,
    CouncilObjective,
    DebateResult,
    FanOutResult,
    ResearchReport,
    Stance,
    Vote,
    VoteResult,
    consensus_from_votes,
)
from straw_hats.providers.base import BaseProvider, CompletionChunk
from straw_hats.providers.registry import ProviderRegistry


class CouncilProvider(BaseProvider):
    """Full-pipeline fake: framing, research, debate, vote, and judge."""

    def __init__(self, model: str, *, challenge: str | None, vote: str) -> None:
        self.model = model
        self.challenge = challenge
        self.vote = vote
        self.judge_prompt: str | None = None

    async def complete(self, request):
        system = request.messages[0].content
        user = request.messages[-1].content
        if "Captain of a research council" in system:
            yield CompletionChunk(
                delta="OBJECTIVE: Pick a database.\nRUBRIC:\n- cost\n- scale"
            )
        elif "independent expert researcher" in system:
            yield CompletionChunk(
                delta=(
                    f"SUMMARY: {self.model} likes Postgres.\n"
                    "FINDINGS:\n- Postgres is reliable [confidence: 0.9]\n"
                    "RECOMMENDATION: Use PostgreSQL."
                )
            )
        elif "reviewing anonymized reports" in system:
            challenges = (
                f"- {self.challenge} :: doubtful [confidence: 0.7]"
                if self.challenge else ""
            )
            yield CompletionChunk(
                delta=f"AGREEMENTS:\n- ok\nCHALLENGES:\n{challenges}\nREVISIONS:\n- none"
            )
        elif "voting on a single contested claim" in system:
            yield CompletionChunk(
                delta=f"VOTE: {self.vote.upper()}\nRATIONALE: r\nCONFIDENCE: 0.8"
            )
        else:  # judge
            self.judge_prompt = user
            yield CompletionChunk(delta="FINAL: Use PostgreSQL. It won the council.")

    async def test_connection(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return [self.model]


def registry_with(providers):
    reg = ProviderRegistry()
    for model, prov in providers.items():
        reg._instances[model] = prov
        reg._providers[model] = prov
    return reg


# ---------------------------------------------------------------------------
# Consensus meter
# ---------------------------------------------------------------------------

class TestConsensusMeter:
    def test_no_contested_is_full_consensus(self) -> None:
        assert consensus_from_votes([]) == 1.0

    def test_unanimous_point(self) -> None:
        o = ContestedOutcome(
            point=ContestedPoint(statement="x"),
            agree_weight=3.0, disagree_weight=0.0,
        )
        assert consensus_from_votes([o]) == 1.0

    def test_knife_edge_split(self) -> None:
        o = ContestedOutcome(
            point=ContestedPoint(statement="x"),
            agree_weight=1.0, disagree_weight=1.0,
        )
        assert consensus_from_votes([o]) == 0.5

    def test_all_abstain_is_uncertain(self) -> None:
        o = ContestedOutcome(point=ContestedPoint(statement="x"))
        assert consensus_from_votes([o]) == 0.5


# ---------------------------------------------------------------------------
# Synthesis
# ---------------------------------------------------------------------------

class TestSynthesize:
    @pytest.mark.asyncio
    async def test_judge_receives_reports_and_votes(self) -> None:
        judge = CouncilProvider("judge", challenge=None, vote="agree")
        reg = registry_with({"judge": judge})
        engine = CouncilEngine(reg, captain_model="judge")

        fanout = FanOutResult(
            council_id="c1",
            objective=CouncilObjective(original_prompt="p", objective="Pick a db"),
            participants=["judge"],
            reports=[ResearchReport(model="judge", summary="s", recommendation="pg")],
        )
        debate = DebateResult(council_id="c1")
        votes = VoteResult(
            council_id="c1",
            outcomes=[
                ContestedOutcome(
                    point=ContestedPoint(statement="Postgres scales poorly"),
                    votes=[Vote(model="judge", stance=Stance.DISAGREE)],
                    disagree_weight=1.0, disagree_count=1,
                    consensus=Stance.DISAGREE,
                )
            ],
        )
        answer = await engine.synthesize(fanout, debate, votes)
        assert "PostgreSQL" in answer
        # The judge's prompt must contain the objective, a report, and the vote.
        assert "OBJECTIVE" in judge.judge_prompt
        assert "Report 1" in judge.judge_prompt
        assert "Postgres scales poorly" in judge.judge_prompt

    @pytest.mark.asyncio
    async def test_judge_model_override(self) -> None:
        engine = CouncilEngine(
            ProviderRegistry(), captain_model="cap",
            council=CouncilConfig(judge="special-judge"),
        )
        assert engine.judge_model == "special-judge"

    @pytest.mark.asyncio
    async def test_judge_defaults_to_captain(self) -> None:
        engine = CouncilEngine(ProviderRegistry(), captain_model="cap")
        assert engine.judge_model == "cap"


# ---------------------------------------------------------------------------
# End-to-end run
# ---------------------------------------------------------------------------

class TestRun:
    @pytest.mark.asyncio
    async def test_full_pipeline(self) -> None:
        reg = registry_with({
            "m1": CouncilProvider("m1", challenge="Postgres scales poorly", vote="agree"),
            "m2": CouncilProvider("m2", challenge="Mongo loses data", vote="disagree"),
            "m3": CouncilProvider("m3", challenge=None, vote="agree"),
        })
        ledger = CostLedger()
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(participants="all"), cost_ledger=ledger,
        )
        result = await engine.run("what database should I use?")

        assert not result.aborted
        assert "PostgreSQL" in result.final_answer
        assert len(result.reports) == 3
        assert result.debate is not None and result.votes is not None
        assert 0.0 <= result.consensus_meter <= 1.0
        # Two distinct contested points were raised.
        assert len(result.votes.outcomes) == 2
        # Cost accumulated across every stage of the council.
        assert result.actual_cost == pytest.approx(ledger.council_total(result.council_id))
        assert result.actual_cost > 0

    @pytest.mark.asyncio
    async def test_run_aborts_when_no_models(self) -> None:
        engine = CouncilEngine(ProviderRegistry(), captain_model="none")
        result = await engine.run("anything", available_models=[])
        assert result.aborted
        assert result.final_answer == ""
        assert result.debate is None

    @pytest.mark.asyncio
    async def test_dissent_preserved(self) -> None:
        reg = registry_with({
            "m1": CouncilProvider("m1", challenge="Postgres scales poorly", vote="agree"),
            "m2": CouncilProvider("m2", challenge=None, vote="disagree"),
        })
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(participants="all", vote_weighting="equal"),
        )
        result = await engine.run("pick a database")
        # m1+m2 vote agree/disagree → tie → no consensus, recorded in dissent log.
        assert result.dissent
