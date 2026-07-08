"""Tests for Council Memory — persistence, search, seeding (§15)."""
from __future__ import annotations

import pytest
import pytest_asyncio

from straw_hats.features.council import (
    ContestedOutcome,
    ContestedPoint,
    CouncilObjective,
    CouncilResult,
    CouncilStore,
    HashingEmbedder,
    ResearchReport,
    Stance,
    VoteResult,
)


def make_result(
    council_id: str,
    objective: str,
    final_answer: str,
    *,
    consensus: float = 0.9,
    participants=("m1", "m2"),
) -> CouncilResult:
    return CouncilResult(
        council_id=council_id,
        objective=CouncilObjective(original_prompt="p", objective=objective),
        final_answer=final_answer,
        consensus_meter=consensus,
        participants=list(participants),
        reports=[ResearchReport(model="m1", summary=f"about {objective}")],
        actual_cost=0.12,
    )


@pytest_asyncio.fixture
async def store(tmp_path):
    s = CouncilStore(db_path=tmp_path / "councils.db")
    await s.initialize()
    yield s
    await s.close()


class TestEmbedder:
    def test_normalized_and_deterministic(self) -> None:
        emb = HashingEmbedder(dim=64)
        v1 = emb.embed("postgres scales well")
        v2 = emb.embed("postgres scales well")
        assert v1 == v2                             # deterministic
        assert abs(sum(x * x for x in v1) - 1.0) < 1e-9   # L2-normalized

    def test_empty_text(self) -> None:
        assert HashingEmbedder(dim=8).embed("") == [0.0] * 8


class TestPersistence:
    @pytest.mark.asyncio
    async def test_save_and_get_roundtrip(self, store) -> None:
        result = make_result("c1", "pick a database", "Use PostgreSQL.")
        result.votes = VoteResult(
            council_id="c1",
            outcomes=[
                ContestedOutcome(
                    point=ContestedPoint(statement="mongo is safe"),
                    consensus=Stance.DISAGREE, dissent=["m2"],
                )
            ],
        )
        await store.save(result)

        loaded = await store.get("c1")
        assert loaded is not None
        assert loaded.final_answer == "Use PostgreSQL."
        assert loaded.consensus_meter == 0.9
        assert loaded.votes.outcomes[0].dissent == ["m2"]

    @pytest.mark.asyncio
    async def test_get_missing_returns_none(self, store) -> None:
        assert await store.get("nope") is None

    @pytest.mark.asyncio
    async def test_resave_does_not_duplicate(self, store) -> None:
        r = make_result("c1", "pick a database", "Use PostgreSQL.")
        await store.save(r)
        r.final_answer = "Use Postgres, updated."
        await store.save(r)
        assert len(await store.recent()) == 1
        assert (await store.get("c1")).final_answer == "Use Postgres, updated."

    @pytest.mark.asyncio
    async def test_recent_ordering(self, store) -> None:
        await store.save(make_result("c1", "databases", "a"))
        await store.save(make_result("c2", "caching", "b"))
        recent = await store.recent()
        assert {s.council_id for s in recent} == {"c1", "c2"}


class TestSearch:
    @pytest.mark.asyncio
    async def test_fts_keyword_search(self, store) -> None:
        await store.save(make_result("c1", "choosing a database engine", "Use PG."))
        await store.save(make_result("c2", "picking a CSS framework", "Use Tailwind."))
        hits = await store.search("database")
        assert [h.council_id for h in hits] == ["c1"]

    @pytest.mark.asyncio
    async def test_fts_malformed_query_is_safe(self, store) -> None:
        await store.save(make_result("c1", "databases", "a"))
        assert await store.search('"unterminated') == []

    @pytest.mark.asyncio
    async def test_semantic_search_ranks_by_similarity(self, store) -> None:
        await store.save(make_result("c1", "best database for scaling", "Use PG."))
        await store.save(make_result("c2", "favorite pizza toppings", "Pepperoni."))
        hits = await store.semantic_search("which database scales best", limit=2)
        assert hits[0].council_id == "c1"


class TestSeeding:
    @pytest.mark.asyncio
    async def test_seed_context_returns_relevant_prior(self, store) -> None:
        await store.save(
            make_result("c1", "best database for scaling", "Use PostgreSQL.")
        )
        seed = await store.seed_context("what database should I pick to scale?")
        assert "PostgreSQL" in seed
        assert "prior council" in seed.lower()

    @pytest.mark.asyncio
    async def test_seed_context_empty_when_nothing_stored(self, store) -> None:
        assert await store.seed_context("anything at all") == ""


class TestEngineIntegration:
    @pytest.mark.asyncio
    async def test_run_persists_council(self, store) -> None:
        from straw_hats.config.settings import CouncilConfig
        from straw_hats.features.council import CouncilEngine
        from straw_hats.providers.base import BaseProvider, CompletionChunk
        from straw_hats.providers.registry import ProviderRegistry

        class P(BaseProvider):
            def __init__(self, model):
                self.model = model

            async def complete(self, request):
                system = request.messages[0].content
                if "Captain of a research council" in system:
                    yield CompletionChunk(delta="OBJECTIVE: pick db\nRUBRIC:\n- cost")
                elif "independent expert researcher" in system:
                    yield CompletionChunk(delta="SUMMARY: s\nRECOMMENDATION: pg")
                elif "reviewing anonymized reports" in system:
                    yield CompletionChunk(
                        delta="AGREEMENTS:\n- ok\nCHALLENGES:\n\nREVISIONS:\n- none"
                    )
                else:
                    yield CompletionChunk(delta="FINAL: Use PostgreSQL.")

            async def test_connection(self):
                return True

            def list_models(self):
                return [self.model]

        reg = ProviderRegistry()
        for m in ("m1", "m2"):
            reg._instances[m] = reg._providers[m] = P(m)
        engine = CouncilEngine(
            reg, captain_model="m1",
            council=CouncilConfig(participants="all"), store=store,
        )
        result = await engine.run("what database should I use?")

        # The finished council was persisted and is retrievable.
        stored = await store.get(result.council_id)
        assert stored is not None
        assert stored.final_answer == result.final_answer
        assert len(await store.recent()) == 1
