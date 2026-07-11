"""Tests for Crew Mode — plan, execute, escalate (SHIP_PRD_V2 §7.2, §12)."""
from __future__ import annotations

import pytest

from straw_hats.features.crew import CrewEngine, TaskStatus
from straw_hats.features.crew.schemas import parse_plan
from straw_hats.providers.base import BaseProvider, CompletionChunk
from straw_hats.providers.registry import ProviderRegistry


class CrewProvider(BaseProvider):
    """Captain plans; specialists return their work."""

    def __init__(self, model: str) -> None:
        self.model = model

    async def complete(self, request):
        system = request.messages[0].content
        if "Captain planning a build task" in system:
            yield CompletionChunk(
                delta=(
                    "TASK 1 | role: Navigator | needs: - | design the schema\n"
                    "TASK 2 | role: Bosun | needs: 1 | build the API\n"
                    "TASK 3 | role: Surgeon | needs: 2 | write tests"
                )
            )
        elif "Summarize the crew's delivered work" in system:
            yield CompletionChunk(delta="Built the feature: schema, API, tests.")
        else:
            role = system.split("You are the ")[1].split(" on")[0]
            yield CompletionChunk(delta=f"{role} did the work.")

    async def test_connection(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return [self.model]


def registry(models):
    reg = ProviderRegistry()
    for m in models:
        reg._instances[m] = reg._providers[m] = CrewProvider(m)
    return reg


async def collect(engine, prompt, **kw):
    events: list[dict] = []

    async def on_event(e: dict) -> None:
        events.append(e)

    result = await engine.run(prompt, on_event=on_event, **kw)
    return result, events


# ---------------------------------------------------------------------------
# Plan parsing
# ---------------------------------------------------------------------------

class TestParsePlan:
    def test_basic(self) -> None:
        tasks = parse_plan(
            "TASK 1 | role: Bosun | needs: - | build it\n"
            "TASK 2 | role: Surgeon | needs: 1 | test it"
        )
        assert len(tasks) == 2
        assert tasks[0].role == "Bosun"
        assert tasks[0].depends_on == []
        assert tasks[1].depends_on == [1]

    def test_escalate_flag(self) -> None:
        tasks = parse_plan("TASK 1 | role: Navigator | needs: - | escalate | pick a db")
        assert tasks[0].escalate is True

    def test_multiple_deps(self) -> None:
        tasks = parse_plan("TASK 3 | role: Scribe | needs: 1, 2 | document")
        assert tasks[0].depends_on == [1, 2]

    def test_skips_garbage(self) -> None:
        assert parse_plan("just some prose\nno tasks here") == []


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

class TestCrewExecution:
    @pytest.mark.asyncio
    async def test_full_run(self) -> None:
        reg = registry(["cap", "cheap"])
        engine = CrewEngine(reg, captain_model="cap")
        result, events = await collect(engine, "build me an auth feature")

        assert not result.aborted
        assert len(result.tasks) == 3
        assert all(t.status is TaskStatus.DONE for t in result.tasks)
        assert "feature" in result.summary
        types = [e["type"] for e in events]
        assert types[0] == "crew_started"
        assert "plan_ready" in types
        assert types.count("task_completed") == 3
        assert types[-1] == "crew_completed"

    @pytest.mark.asyncio
    async def test_dependency_order(self) -> None:
        reg = registry(["cap"])
        engine = CrewEngine(reg, captain_model="cap")
        _, events = await collect(engine, "build it")
        starts = [e["id"] for e in events if e["type"] == "task_started"]
        # Task 1 must start before 2, and 2 before 3 (chain of deps).
        assert starts.index(1) < starts.index(2) < starts.index(3)

    @pytest.mark.asyncio
    async def test_lead_role_gets_captain_model(self) -> None:
        reg = registry(["cap", "cheap"])
        engine = CrewEngine(reg, captain_model="cap")
        result, _ = await collect(engine, "build it")
        navigator = next(t for t in result.tasks if t.role == "Navigator")
        assert navigator.model == "cap"  # lead role
        bosun = next(t for t in result.tasks if t.role == "Bosun")
        assert bosun.model in ("cap", "cheap")

    @pytest.mark.asyncio
    async def test_empty_plan_aborts(self) -> None:
        class NoPlan(CrewProvider):
            async def complete(self, request):
                yield CompletionChunk(delta="I have no plan.")

        reg = ProviderRegistry()
        reg._instances["cap"] = reg._providers["cap"] = NoPlan("cap")
        engine = CrewEngine(reg, captain_model="cap")
        result, events = await collect(engine, "build it")
        assert result.aborted
        assert any(e["type"] == "crew_aborted" for e in events)


# ---------------------------------------------------------------------------
# Escalation to Council
# ---------------------------------------------------------------------------

class TestEscalation:
    @pytest.mark.asyncio
    async def test_task_escalates_to_council(self) -> None:
        class Planner(CrewProvider):
            async def complete(self, request):
                system = request.messages[0].content
                if "Captain planning a build task" in system:
                    yield CompletionChunk(
                        delta="TASK 1 | role: Navigator | needs: - | escalate | choose a db"
                    )
                elif "Summarize" in system:
                    yield CompletionChunk(delta="done")
                else:
                    yield CompletionChunk(delta="work")

        reg = ProviderRegistry()
        reg._instances["cap"] = reg._providers["cap"] = Planner("cap")

        class FakeCouncil:
            async def run(self, prompt):
                class R:
                    council_id = "c1"
                    final_answer = "Use PostgreSQL."
                    consensus_meter = 0.9
                return R()

        engine = CrewEngine(reg, captain_model="cap", council_engine=FakeCouncil())
        result, events = await collect(engine, "build it")

        task = result.tasks[0]
        assert task.status is TaskStatus.ESCALATED
        assert task.output == "Use PostgreSQL."
        assert result.escalations == 1
        assert any(e["type"] == "crew_escalation" for e in events)
