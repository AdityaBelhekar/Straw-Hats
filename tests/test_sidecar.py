"""Tests for the backend sidecar API (SHIP_PRD_V2 §20)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from straw_hats.config.settings import CouncilConfig, StrawHatsSettings
from straw_hats.features.council import CouncilStore
from straw_hats.providers.base import BaseProvider, CompletionChunk
from straw_hats.providers.registry import ProviderRegistry
from straw_hats.sidecar import HarnessService, create_app


class CouncilProvider(BaseProvider):
    def __init__(self, model: str) -> None:
        self.model = model

    async def complete(self, request):
        system = request.messages[0].content
        if "Captain of a research council" in system:
            yield CompletionChunk(delta="OBJECTIVE: pick a database\nRUBRIC:\n- cost")
        elif "independent expert researcher" in system:
            yield CompletionChunk(delta="SUMMARY: s\nRECOMMENDATION: pg")
        elif "reviewing anonymized reports" in system:
            yield CompletionChunk(
                delta="AGREEMENTS:\n- ok\nCHALLENGES:\n"
                "- pg scales poorly :: no [confidence: 0.6]\nREVISIONS:\n- none"
            )
        elif "voting on a single contested claim" in system:
            yield CompletionChunk(delta="VOTE: DISAGREE\nRATIONALE: r\nCONFIDENCE: 0.8")
        else:
            yield CompletionChunk(delta="FINAL: Use PostgreSQL.")

    async def test_connection(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return [self.model]


@pytest.fixture
def service(tmp_path):
    reg = ProviderRegistry()
    for m in ("m1", "m2"):
        reg._instances[m] = reg._providers[m] = CouncilProvider(m)
    settings = StrawHatsSettings(council=CouncilConfig(participants="all"))
    store = CouncilStore(db_path=tmp_path / "councils.db")
    return HarnessService(
        settings=settings, registry=reg, store=store, captain_model="m1"
    )


@pytest.fixture
def client(service):
    with TestClient(create_app(service)) as c:
        yield c


class TestInfoEndpoints:
    def test_health(self, client) -> None:
        r = client.get("/health")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["captain"] == "m1"
        assert body["models"] == 2

    def test_models(self, client) -> None:
        r = client.get("/models")
        models = r.json()["models"]
        assert {m["model"] for m in models} == {"m1", "m2"}
        assert any(m["is_captain"] for m in models)

    def test_classify(self, client) -> None:
        r = client.post("/classify", json={"prompt": "research the best database"})
        body = r.json()
        assert body["path"] == "council"
        assert "reason" in body


class TestCouncilEndpoints:
    def test_run_council_blocking(self, client) -> None:
        r = client.post("/council", json={"prompt": "what database should I use?"})
        body = r.json()
        assert body["final_answer"].startswith("FINAL") or "PostgreSQL" in body["final_answer"]
        assert body["consensus_meter"] is not None
        assert len(body["reports"]) == 2

    def test_council_persisted_and_listable(self, client) -> None:
        client.post("/council", json={"prompt": "pick a database"})
        listing = client.get("/councils").json()["councils"]
        assert len(listing) == 1
        cid = listing[0]["council_id"]

        fetched = client.get(f"/councils/{cid}").json()
        assert fetched["council_id"] == cid

        hits = client.get("/councils/search", params={"q": "database"}).json()
        assert len(hits["councils"]) == 1

    def test_get_missing_council(self, client) -> None:
        r = client.get("/councils/does-not-exist")
        assert r.json()["error"] == "not_found"


class TestStreaming:
    def test_ws_streams_events_then_result(self, client) -> None:
        with client.websocket_connect("/ws/council") as ws:
            ws.send_json({"prompt": "what database should I use?"})
            types = []
            while True:
                msg = ws.receive_json()
                types.append(msg["type"])
                if msg["type"] == "result":
                    result = msg["result"]
                    break

        # The lifecycle events streamed before the final result.
        assert "objective_framed" in types
        assert "fanout_started" in types
        assert types.count("report_completed") == 2
        assert "debate_completed" in types
        assert "vote_completed" in types
        assert "council_completed" in types
        assert types[-1] == "result"
        assert result["final_answer"]
