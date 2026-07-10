"""Tests for in-app SOS signals from a council (SHIP_PRD_V2 §16.3)."""
from __future__ import annotations

import pytest

from straw_hats.config.settings import CouncilConfig
from straw_hats.features.council import CouncilEngine
from straw_hats.providers.base import BaseProvider, CompletionChunk
from straw_hats.providers.registry import ProviderRegistry


class Provider(BaseProvider):
    def __init__(self, model: str, *, fail: bool = False) -> None:
        self.model = model
        self.fail = fail

    async def complete(self, request):
        if self.fail:
            yield CompletionChunk(delta="[Error: boom]", finish_reason="error")
        else:
            yield CompletionChunk(delta="SUMMARY: s\nRECOMMENDATION: r")

    async def test_connection(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return [self.model]


def registry(models, failing=()):
    reg = ProviderRegistry()
    for m in models:
        reg._instances[m] = reg._providers[m] = Provider(m, fail=(m in failing))
    return reg


async def collect(engine, prompt, **kw):
    events: list[dict] = []

    async def on_event(e: dict) -> None:
        events.append(e)

    result = await engine.run(prompt, on_event=on_event, **kw)
    sos = [e for e in events if e["type"] == "sos"]
    return result, sos


class TestSOS:
    @pytest.mark.asyncio
    async def test_no_models_raises_sos(self) -> None:
        engine = CouncilEngine(ProviderRegistry(), captain_model="none")
        result, sos = await collect(engine, "anything", available_models=[])
        assert result.aborted
        assert len(sos) == 1
        assert sos[0]["kind"] == "no_models"
        assert "configure_models" in sos[0]["actions"]

    @pytest.mark.asyncio
    async def test_budget_cap_raises_sos(self) -> None:
        reg = registry(["claude-opus-4-8"])
        engine = CouncilEngine(
            reg, captain_model="claude-opus-4-8",
            council=CouncilConfig(participants="all", max_cost_per_council=0.0001),
        )
        result, sos = await collect(engine, "pick a database")
        assert result.aborted
        assert sos[0]["kind"] == "budget"
        assert "raise_budget" in sos[0]["actions"]

    @pytest.mark.asyncio
    async def test_all_models_fail_raises_sos(self) -> None:
        reg = registry(["m1", "m2"], failing=["m1", "m2"])
        engine = CouncilEngine(
            reg, captain_model="m1", council=CouncilConfig(participants="all")
        )
        result, sos = await collect(engine, "pick a database")
        assert result.aborted
        assert sos[0]["kind"] == "errors"
        assert "retry" in sos[0]["actions"]

    @pytest.mark.asyncio
    async def test_healthy_council_has_no_sos(self) -> None:
        reg = registry(["m1", "m2"])
        engine = CouncilEngine(
            reg, captain_model="m1", council=CouncilConfig(participants="all")
        )
        _, sos = await collect(engine, "pick a database")
        assert sos == []
