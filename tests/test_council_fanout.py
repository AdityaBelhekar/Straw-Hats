"""Tests for the Council Engine — Stage 1 fan-out (SHIP_PRD_V2 §8.1–8.2)."""
from __future__ import annotations

import pytest

from straw_hats.config.settings import CouncilConfig
from straw_hats.features.cost import CostLedger, PriceBook
from straw_hats.features.council import (
    CouncilEngine,
    ParticipantSelector,
    ResearchReport,
)
from straw_hats.features.profiler import ModelProfile
from straw_hats.providers.base import BaseProvider, CompletionChunk
from straw_hats.providers.registry import ProviderRegistry


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------

class FakeProvider(BaseProvider):
    """Returns canned, well-formatted council responses per model."""

    def __init__(self, model: str, *, fail: bool = False) -> None:
        self.model = model
        self.fail = fail
        self.calls: list[list] = []

    async def complete(self, request):
        self.calls.append(request.messages)
        if self.fail:
            yield CompletionChunk(delta="[Error: boom]", finish_reason="error")
            return
        system = request.messages[0].content
        if "Captain of a research council" in system:
            yield CompletionChunk(
                delta=(
                    "OBJECTIVE: Choose the best database for the app.\n"
                    "RUBRIC:\n- scalability\n- cost\n- team familiarity"
                )
            )
        else:  # research agent
            yield CompletionChunk(
                delta=(
                    f"SUMMARY: {self.model} recommends Postgres.\n"
                    "FINDINGS:\n"
                    "- Postgres scales well [confidence: 0.9]\n"
                    "- Mongo is faster to prototype [confidence: 0.6]\n"
                    "RECOMMENDATION: Use PostgreSQL."
                )
            )

    async def test_connection(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return [self.model]


def make_registry(models, failing=()):
    reg = ProviderRegistry()
    for m in models:
        provider = FakeProvider(m, fail=(m in failing))
        reg._instances[m] = provider
        reg._providers[m] = provider
    return reg


# ---------------------------------------------------------------------------
# Report parsing
# ---------------------------------------------------------------------------

class TestReportParsing:
    def test_structured_parse(self) -> None:
        raw = (
            "SUMMARY: A short summary.\n"
            "FINDINGS:\n- claim one [confidence: 0.8]\n- claim two\n"
            "RECOMMENDATION: do the thing"
        )
        r = ResearchReport.parse("m", raw)
        assert r.summary == "A short summary."
        assert r.recommendation == "do the thing"
        assert len(r.findings) == 2
        assert r.findings[0].statement == "claim one"
        assert r.findings[0].confidence == 0.8
        assert r.findings[1].confidence == 0.5  # default

    def test_unstructured_falls_back_to_summary(self) -> None:
        r = ResearchReport.parse("m", "just some free text with no headers")
        assert r.summary == "just some free text with no headers"
        assert r.findings == []
        assert r.ok

    def test_error_sentinel_detected(self) -> None:
        r = ResearchReport.parse("m", "[Error: rate limited]")
        assert not r.ok
        assert r.error is not None


# ---------------------------------------------------------------------------
# Participant selection
# ---------------------------------------------------------------------------

class TestParticipantSelector:
    def test_top_n_by_research_fitness(self) -> None:
        profiles = {
            "a": ModelProfile(model="a", research_depth=0.9),
            "b": ModelProfile(model="b", research_depth=0.5),
            "c": ModelProfile(model="c", research_depth=0.2),
        }
        sel = ParticipantSelector(
            CouncilConfig(participants="top_n", top_n=2), profiles=profiles
        )
        assert sel.select(["a", "b", "c"]) == ["a", "b"]

    def test_all_mode(self) -> None:
        sel = ParticipantSelector(CouncilConfig(participants="all"))
        assert sel.select(["a", "b", "c"]) == ["a", "b", "c"]

    def test_dedupe(self) -> None:
        sel = ParticipantSelector(CouncilConfig(participants="all"))
        assert sel.select(["a", "a", "b"]) == ["a", "b"]

    def test_under_cost_trims(self) -> None:
        pb = PriceBook()
        sel = ParticipantSelector(
            CouncilConfig(participants="under_cost", max_cost_per_council=0.01),
            pricebook=pb,
        )
        # opus is expensive, gpt-4o-mini cheap; cheapest-first accumulation.
        chosen = sel.select(["claude-opus-4-8", "gpt-4o-mini"])
        assert "gpt-4o-mini" in chosen


# ---------------------------------------------------------------------------
# Engine fan-out
# ---------------------------------------------------------------------------

class TestFanOut:
    @pytest.mark.asyncio
    async def test_basic_fanout(self) -> None:
        reg = make_registry(["m1", "m2", "m3"])
        engine = CouncilEngine(
            reg, captain_model="m1", council=CouncilConfig(participants="all")
        )
        result = await engine.convene_fanout("what database should I use?")

        assert not result.aborted
        assert set(result.participants) == {"m1", "m2", "m3"}
        assert len(result.reports) == 3
        assert all(r.ok for r in result.reports)
        # Objective + rubric were parsed from the Captain framing call.
        assert "database" in result.objective.objective.lower()
        assert result.objective.rubric.criteria == [
            "scalability", "cost", "team familiarity"
        ]
        # Each report parsed two findings.
        assert all(len(r.findings) == 2 for r in result.reports)

    @pytest.mark.asyncio
    async def test_blind_research_prompts_have_no_peer_reports(self) -> None:
        reg = make_registry(["m1", "m2"])
        engine = CouncilEngine(
            reg, captain_model="m1", council=CouncilConfig(participants="all")
        )
        await engine.convene_fanout("pick a database")
        # Every research user-prompt should only carry the objective, never
        # another participant's report.
        for model in ("m1", "m2"):
            provider = reg.get_provider(model)
            research_calls = [
                msgs for msgs in provider.calls
                if "independent expert researcher" in msgs[0].content
            ]
            for msgs in research_calls:
                assert "SUMMARY:" not in msgs[1].content

    @pytest.mark.asyncio
    async def test_cost_recorded_per_council(self) -> None:
        reg = make_registry(["m1", "m2"])
        ledger = CostLedger()
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(participants="all"), cost_ledger=ledger,
        )
        result = await engine.convene_fanout("pick a database")
        assert result.actual_cost > 0
        assert ledger.council_total(result.council_id) == pytest.approx(
            result.actual_cost
        )

    @pytest.mark.asyncio
    async def test_one_failing_model_does_not_sink_council(self) -> None:
        reg = make_registry(["m1", "m2", "m3"], failing=["m2"])
        engine = CouncilEngine(
            reg, captain_model="m1", council=CouncilConfig(participants="all")
        )
        result = await engine.convene_fanout("pick a database")
        assert len(result.reports) == 3
        assert len(result.ok_reports) == 2
        failed = [r for r in result.reports if not r.ok]
        assert failed[0].model == "m2"

    @pytest.mark.asyncio
    async def test_cost_cap_trims_participants(self) -> None:
        reg = make_registry(["claude-opus-4-8", "gpt-4o-mini"])
        # Cap so low only the cheapest single model fits.
        engine = CouncilEngine(
            reg, captain_model="gpt-4o-mini",
            council=CouncilConfig(participants="all", max_cost_per_council=0.001),
        )
        result = await engine.convene_fanout("pick a database")
        assert result.participants == ["gpt-4o-mini"]

    @pytest.mark.asyncio
    async def test_no_models_aborts(self) -> None:
        reg = make_registry([])
        engine = CouncilEngine(reg, captain_model="none")
        result = await engine.convene_fanout("anything")
        assert result.aborted
        assert "No models" in result.abort_reason
