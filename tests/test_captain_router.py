"""Tests for Captain routing (SHIP_PRD_V2 §7, §9)."""
from __future__ import annotations

from straw_hats.config.settings import CouncilConfig, RoutingConfig
from straw_hats.core.captain_router import (
    CaptainRouter,
    HandlingPath,
    parse_force_prefix,
)
from straw_hats.features.cost import TaskDifficulty


class TestForcePrefix:
    def test_no_prefix(self) -> None:
        path, prefixed, cleaned = parse_force_prefix("hello world")
        assert path is None and prefixed is False and cleaned == "hello world"

    def test_quick_prefix(self) -> None:
        path, prefixed, cleaned = parse_force_prefix("/quick summarize this")
        assert path is HandlingPath.QUICK
        assert prefixed is True
        assert cleaned == "summarize this"

    def test_council_prefix_case_insensitive(self) -> None:
        path, _, cleaned = parse_force_prefix("/COUNCIL best database?")
        assert path is HandlingPath.COUNCIL
        assert cleaned == "best database?"

    def test_auto_prefix_clears_force(self) -> None:
        path, prefixed, cleaned = parse_force_prefix("/auto do the thing")
        assert path is None and prefixed is True and cleaned == "do the thing"

    def test_bare_prefix(self) -> None:
        path, _, cleaned = parse_force_prefix("/crew")
        assert path is HandlingPath.CREW and cleaned == ""

    def test_prefix_only_at_start(self) -> None:
        # A slash-word mid-sentence is not a force prefix.
        path, _, cleaned = parse_force_prefix("tell me about /council mode")
        assert path is None and cleaned == "tell me about /council mode"


class TestAutoClassification:
    def setup_method(self) -> None:
        self.router = CaptainRouter()

    def test_council_on_research_intent(self) -> None:
        d = self.router.route("research the best database for my use case")
        assert d.path is HandlingPath.COUNCIL
        assert d.forced is False
        assert "council" in d.reason.lower()

    def test_council_on_critical_difficulty(self) -> None:
        d = self.router.route("is this authentication flow secure?")
        assert d.path is HandlingPath.COUNCIL
        assert d.difficulty is TaskDifficulty.CRITICAL

    def test_crew_on_build_intent(self) -> None:
        d = self.router.route("build me an auth system with tests")
        assert d.path is HandlingPath.CREW

    def test_quick_on_trivial(self) -> None:
        d = self.router.route("reformat this JSON")
        assert d.path is HandlingPath.QUICK
        assert d.difficulty is TaskDifficulty.TRIVIAL

    def test_hard_reasoning_goes_council(self) -> None:
        d = self.router.route("optimize the throughput of this pipeline")
        assert d.path is HandlingPath.COUNCIL

    def test_council_intent_beats_crew_when_both(self) -> None:
        # "analyze" (council) + "implement" (crew) — council wins.
        d = self.router.route("analyze and compare options to implement caching")
        assert d.path is HandlingPath.COUNCIL


class TestAutoTriggerDisabled:
    def test_no_council_when_auto_trigger_off(self) -> None:
        router = CaptainRouter(council=CouncilConfig(auto_trigger=False))
        d = router.route("research the best database")
        # Falls back to Quick since it's not a build task.
        assert d.path is HandlingPath.QUICK

    def test_hard_task_falls_back_to_quick_when_off(self) -> None:
        router = CaptainRouter(council=CouncilConfig(auto_trigger=False))
        d = router.route("optimize the throughput of this pipeline")
        assert d.path is HandlingPath.QUICK


class TestForcedRouting:
    def test_forced_quick(self) -> None:
        d = CaptainRouter().route("/quick research the best database")
        assert d.path is HandlingPath.QUICK
        assert d.forced is True
        assert d.prompt == "research the best database"

    def test_forced_council_on_trivial(self) -> None:
        d = CaptainRouter().route("/council reformat this JSON")
        assert d.path is HandlingPath.COUNCIL
        assert d.forced is True


class TestModelResolution:
    def test_quick_model_preferred(self) -> None:
        router = CaptainRouter(
            routing=RoutingConfig(quick_model="gemini-3-flash"),
            captain_model="claude-opus-4-8",
        )
        d = router.route("reformat this JSON")
        assert d.target_model == "gemini-3-flash"

    def test_difficulty_map_fallback(self) -> None:
        router = CaptainRouter(
            routing=RoutingConfig(difficulty_map={"trivial": "ollama/llama3.3"}),
            captain_model="claude-opus-4-8",
        )
        d = router.route("reformat this JSON")
        assert d.target_model == "ollama/llama3.3"

    def test_captain_fallback(self) -> None:
        router = CaptainRouter(captain_model="claude-opus-4-8")
        d = router.route("reformat this JSON")
        assert d.target_model == "claude-opus-4-8"

    def test_no_target_for_council(self) -> None:
        d = CaptainRouter().route("research the best database")
        assert d.target_model is None
