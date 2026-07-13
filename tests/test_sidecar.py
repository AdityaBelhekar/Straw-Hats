"""Tests for the backend sidecar API (SHIP_PRD_V2 §20)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from straw_hats.config.settings import (
    CouncilConfig,
    ProviderConfig,
    StrawHatsSettings,
)
from straw_hats.features.council import CouncilStore
from straw_hats.providers.base import BaseProvider, CompletionChunk
from straw_hats.providers.registry import ProviderRegistry
from straw_hats.security.keystore import EncryptedKeystore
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
        elif "Captain planning a build task" in system:
            yield CompletionChunk(
                delta="TASK 1 | role: Bosun | needs: - | build it\n"
                "TASK 2 | role: Surgeon | needs: 1 | test it"
            )
        elif "Summarize the crew" in system:
            yield CompletionChunk(delta="Built and tested.")
        elif "on a development crew" in system:
            yield CompletionChunk(delta="did the work")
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
    settings = StrawHatsSettings(
        council=CouncilConfig(participants="all"),
        providers=[ProviderConfig(name="anthropic", models=["m1", "m2"])],
    )
    store = CouncilStore(db_path=tmp_path / "councils.db")
    keystore = EncryptedKeystore(base_dir=tmp_path)
    return HarnessService(
        settings=settings, registry=reg, store=store,
        captain_model="m1", keystore=keystore,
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


class TestHelmAndCost:
    def test_get_config(self, client) -> None:
        cfg = client.get("/config").json()
        assert cfg["council"]["participants"] == "all"
        assert "cost" in cfg and "routing" in cfg
        # No secrets in the config payload.
        assert "api_key" not in str(cfg)

    def test_update_config_persists_editable_block(self, client) -> None:
        r = client.put("/config", json={"council": {"debate_rounds": 3}})
        assert r.json()["council"]["debate_rounds"] == 3
        # Re-read confirms it stuck.
        assert client.get("/config").json()["council"]["debate_rounds"] == 3

    def test_update_config_ignores_non_editable(self, client) -> None:
        # providers is not in the editable allowlist — must be a no-op.
        before = client.get("/providers").json()["providers"]
        client.put("/config", json={"providers": []})
        after = client.get("/providers").json()["providers"]
        assert len(after) == len(before)

    def test_providers_and_key_status(self, client) -> None:
        providers = client.get("/providers").json()["providers"]
        assert providers[0]["name"] == "anthropic"
        assert providers[0]["has_key"] is False

        client.put("/providers/anthropic/key", json={"key": "sk-123"})
        providers = client.get("/providers").json()["providers"]
        assert providers[0]["has_key"] is True

    def test_cost_summary_and_plunder(self, client) -> None:
        client.post("/council", json={"prompt": "pick a database"})
        summary = client.get("/cost/summary").json()
        assert summary["total_spent"] > 0
        plunder = client.get("/cost/plunder").json()
        assert plunder["call_count"] > 0
        assert "by_model_spend" in plunder


class TestSkillsEndpoints:
    def test_list_skills_includes_builtin(self, client) -> None:
        skills = client.get("/skills").json()["skills"]
        names = {s["name"] for s in skills}
        assert "react" in names
        react = next(s for s in skills if s["name"] == "react")
        assert react["source"] == "builtin"
        assert "roles" in react and "tags" in react

    def test_search_skills(self, client) -> None:
        skills = client.get("/skills", params={"q": "react"}).json()["skills"]
        assert skills and all("react" in s["name"] or "react" in s["description"].lower()
                              or any("react" in t for t in s["tags"]) for s in skills)

    def test_get_skill_detail_with_vetting(self, client) -> None:
        skill = client.get("/skills/react").json()
        assert skill["name"] == "react"
        assert skill["body"]
        assert "vetting" in skill and "is_safe" in skill["vetting"]

    def test_get_missing_skill(self, client) -> None:
        assert client.get("/skills/nope-not-real").json()["error"] == "not_found"

    def test_create_skill(self, client, tmp_path, monkeypatch) -> None:
        # Redirect the write target into the temp dir so the test is hermetic.
        monkeypatch.setattr(
            "straw_hats.tools.write_skill._SKILLS_ROOT", tmp_path / "skills"
        )
        r = client.post(
            "/skills",
            json={
                "skill_name": "my-test-skill",
                "description": "a test",
                "body": "# body\nsome safe content",
                "tags": ["t"],
            },
        )
        body = r.json()
        assert body["ok"] is True
        assert body["path"]

    def test_create_skill_rejects_bad_name(self, client) -> None:
        r = client.post(
            "/skills", json={"skill_name": "Bad Name!", "body": "x"}
        )
        assert r.json()["ok"] is False


class TestToolsEndpoints:
    def test_list_tools_and_roles(self, client) -> None:
        body = client.get("/tools").json()
        names = {t["name"] for t in body["tools"]}
        assert {"file_read", "shell_exec", "web_search"} <= names
        assert "Captain" in body["roles"]
        # Default: no restrictions → available to all.
        assert all(t["allowed_roles"] == [] for t in body["tools"])

    def test_set_tool_permission_persists(self, client) -> None:
        r = client.put("/tools/shell_exec/permission", json={"roles": ["Bosun"]})
        assert r.json()["ok"] is True
        tools = client.get("/tools").json()["tools"]
        shell = next(t for t in tools if t["name"] == "shell_exec")
        assert shell["allowed_roles"] == ["Bosun"]

    def test_set_tool_permission_filters_bad_roles(self, client) -> None:
        r = client.put(
            "/tools/shell_exec/permission", json={"roles": ["Bosun", "Nonsense"]}
        )
        assert r.json()["allowed_roles"] == ["Bosun"]

    def test_set_permission_unknown_tool(self, client) -> None:
        r = client.put("/tools/no-such-tool/permission", json={"roles": []})
        assert r.json()["ok"] is False


class TestMCPEndpoints:
    def test_add_list_and_remove_server(self, client) -> None:
        assert client.get("/mcp/servers").json()["servers"] == []

        r = client.put(
            "/mcp/servers",
            json={"name": "filesystem", "command": "npx", "args": ["-y", "@mcp/fs"]},
        )
        assert r.json()["ok"] is True

        servers = client.get("/mcp/servers").json()["servers"]
        assert len(servers) == 1 and servers[0]["name"] == "filesystem"

        # Re-saving the same name replaces rather than duplicates.
        client.put("/mcp/servers", json={"name": "filesystem", "command": "node"})
        servers = client.get("/mcp/servers").json()["servers"]
        assert len(servers) == 1 and servers[0]["command"] == "node"

        client.delete("/mcp/servers/filesystem")
        assert client.get("/mcp/servers").json()["servers"] == []

    def test_add_invalid_server(self, client) -> None:
        r = client.put("/mcp/servers", json={"command": "npx"})  # missing name
        assert r.json()["ok"] is False


class TestFleetEndpoints:
    @pytest.fixture(autouse=True)
    def _tmp_fleet(self, service, tmp_path):
        # Point the FleetManager at a temp dir so tests don't touch ~/.ship.
        from straw_hats.features.fleet import FleetManager

        fm = FleetManager(fleet_dir=tmp_path / "fleet")
        fm._active_file = tmp_path / "active_fleet"
        service._fleet = fm

    def test_create_list_and_switch(self, client) -> None:
        assert client.get("/fleet").json()["ships"] == []

        r = client.post("/fleet", json={"name": "voyager"})
        assert r.json()["ok"] is True
        client.post("/fleet", json={"name": "endeavour"})

        fleet = client.get("/fleet").json()
        assert {s["name"] for s in fleet["ships"]} == {"voyager", "endeavour"}

        r = client.put("/fleet/active", json={"name": "voyager"})
        assert r.json()["active"] == "voyager"
        fleet = client.get("/fleet").json()
        assert fleet["active"] == "voyager"
        assert next(s for s in fleet["ships"] if s["name"] == "voyager")["active"]

    def test_create_rejects_bad_name(self, client) -> None:
        assert client.post("/fleet", json={"name": "a/b"}).json()["ok"] is False

    def test_switch_missing_ship(self, client) -> None:
        assert client.put("/fleet/active", json={"name": "ghost"}).json()["ok"] is False


class TestReckoningEndpoint:
    def test_reckoning_full_when_all_healthy(self, client) -> None:
        r = client.get("/health/reckoning").json()
        assert r["level_name"] == "FULL"
        assert r["degraded"] is False
        assert r["healthy"] == 2 and r["total"] == 2
        assert r["banner"] is None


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

    def test_ws_crew_streams_tasks_then_result(self, client) -> None:
        with client.websocket_connect("/ws/crew") as ws:
            ws.send_json({"prompt": "build me an auth feature"})
            types = []
            while True:
                msg = ws.receive_json()
                types.append(msg["type"])
                if msg["type"] == "result":
                    result = msg["result"]
                    break
        assert "crew_started" in types
        assert "plan_ready" in types
        assert types.count("task_completed") == 2
        assert "crew_completed" in types
        assert len(result["tasks"]) == 2
