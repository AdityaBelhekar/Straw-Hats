"""FastAPI app exposing the harness over localhost HTTP + WebSocket."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from straw_hats.core.logging import get_logger
from straw_hats.sidecar.service import HarnessService

log = get_logger("straw_hats.sidecar.app")


class PromptRequest(BaseModel):
    prompt: str


class ProviderKeyRequest(BaseModel):
    key: str


class CreateSkillRequest(BaseModel):
    skill_name: str
    description: str = ""
    body: str
    roles: list[str] = []
    tags: list[str] = []


class ToolPermissionRequest(BaseModel):
    roles: list[str] = []


class ShipRequest(BaseModel):
    name: str


def create_app(service: HarnessService) -> FastAPI:
    """Build the sidecar FastAPI app bound to *service*."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await service.startup()
        try:
            yield
        finally:
            await service.shutdown()

    app = FastAPI(
        title="The Ship — Backend Sidecar", version="0.2", lifespan=lifespan
    )

    # -- info --------------------------------------------------------------

    @app.get("/health")
    async def health() -> dict:
        return {
            "status": "ok",
            "version": service.settings.version,
            "captain": service.captain_model,
            "models": len(service.registry.list_models()),
        }

    @app.get("/models")
    async def models() -> dict:
        return {"models": service.list_models()}

    @app.post("/classify")
    async def classify(req: PromptRequest) -> dict:
        return service.classify(req.prompt).model_dump(mode="json")

    # -- helm: providers + config ------------------------------------------

    @app.get("/providers")
    async def providers() -> dict:
        return {"providers": service.list_providers()}

    @app.put("/providers/{name}/key")
    async def set_provider_key(name: str, req: ProviderKeyRequest) -> dict:
        service.set_provider_key(name, req.key)
        return {"name": name, "has_key": True}

    @app.get("/config")
    async def get_config() -> dict:
        return service.get_config()

    @app.put("/config")
    async def update_config(patch: dict) -> dict:
        return service.update_config(patch)

    # -- skills ------------------------------------------------------------

    @app.get("/skills")
    async def skills(q: str | None = None) -> dict:
        items = service.search_skills(q) if q else service.list_skills()
        return {"skills": items}

    @app.get("/skills/{name}")
    async def get_skill(name: str) -> dict:
        skill = service.get_skill(name)
        if skill is None:
            return {"error": "not_found", "name": name}
        return skill

    @app.post("/skills")
    async def create_skill(req: CreateSkillRequest) -> dict:
        return await service.create_skill(
            skill_name=req.skill_name,
            description=req.description,
            body=req.body,
            roles=req.roles,
            tags=req.tags,
        )

    # -- tools & permissions -----------------------------------------------

    @app.get("/tools")
    async def tools() -> dict:
        return {"tools": service.list_tools(), "roles": service.agent_roles()}

    @app.put("/tools/{name}/permission")
    async def set_tool_permission(name: str, req: ToolPermissionRequest) -> dict:
        return service.set_tool_permission(name, req.roles)

    # -- MCP servers -------------------------------------------------------

    @app.get("/mcp/servers")
    async def mcp_servers() -> dict:
        return {"servers": service.list_mcp_servers()}

    @app.put("/mcp/servers")
    async def save_mcp_server(server: dict) -> dict:
        return service.save_mcp_server(server)

    @app.delete("/mcp/servers/{name}")
    async def remove_mcp_server(name: str) -> dict:
        return service.remove_mcp_server(name)

    # -- fleet (multi-project) ---------------------------------------------

    @app.get("/fleet")
    async def fleet() -> dict:
        return {"ships": service.list_ships(), "active": service.fleet.get_active()}

    @app.post("/fleet")
    async def create_ship(req: ShipRequest) -> dict:
        return service.create_ship(req.name)

    @app.put("/fleet/active")
    async def switch_ship(req: ShipRequest) -> dict:
        return service.switch_ship(req.name)

    # -- dead reckoning ----------------------------------------------------

    @app.get("/health/reckoning")
    async def reckoning() -> dict:
        return await service.reckoning()

    # -- cost / plunder ----------------------------------------------------

    @app.get("/cost/summary")
    async def cost_summary() -> dict:
        return service.cost_summary()

    @app.get("/cost/plunder")
    async def plunder() -> dict:
        return service.plunder_report().model_dump(mode="json")

    # -- council (blocking) ------------------------------------------------

    @app.post("/council")
    async def run_council(req: PromptRequest) -> dict:
        result = await service.run_council(req.prompt)
        return result.model_dump(mode="json")

    @app.post("/crew")
    async def run_crew(req: PromptRequest) -> dict:
        result = await service.run_crew(req.prompt)
        return result.model_dump(mode="json")

    # -- council memory ----------------------------------------------------

    @app.get("/councils")
    async def recent(limit: int = 20) -> dict:
        summaries = await service.recent_councils(limit)
        return {"councils": [s.model_dump(mode="json") for s in summaries]}

    @app.get("/councils/search")
    async def search(q: str, limit: int = 10) -> dict:
        summaries = await service.search_councils(q, limit)
        return {"councils": [s.model_dump(mode="json") for s in summaries]}

    @app.get("/councils/{council_id}")
    async def get_council(council_id: str) -> dict:
        result = await service.get_council(council_id)
        if result is None:
            return {"error": "not_found", "council_id": council_id}
        return result.model_dump(mode="json")

    # -- council (streaming) -----------------------------------------------

    @app.websocket("/ws/council")
    async def council_ws(ws: WebSocket) -> None:
        """Run a council, streaming each stage event, then the final result."""
        await ws.accept()
        try:
            data = await ws.receive_json()
        except WebSocketDisconnect:
            return
        prompt = (data or {}).get("prompt", "")

        async def on_event(event: dict) -> None:
            await ws.send_json(event)

        try:
            result = await service.run_council(prompt, on_event=on_event)
            await ws.send_json(
                {"type": "result", "result": result.model_dump(mode="json")}
            )
        except WebSocketDisconnect:
            return
        except Exception as e:  # noqa: BLE001 — report, don't crash the socket
            log.warning(f"Council over WS failed: {e}")
            await ws.send_json({"type": "error", "message": str(e)})
        finally:
            await ws.close()

    @app.websocket("/ws/crew")
    async def crew_ws(ws: WebSocket) -> None:
        """Run a crew task, streaming task events, then the final result."""
        await ws.accept()
        try:
            data = await ws.receive_json()
        except WebSocketDisconnect:
            return
        prompt = (data or {}).get("prompt", "")

        async def on_event(event: dict) -> None:
            await ws.send_json(event)

        try:
            result = await service.run_crew(prompt, on_event=on_event)
            await ws.send_json(
                {"type": "result", "result": result.model_dump(mode="json")}
            )
        except WebSocketDisconnect:
            return
        except Exception as e:  # noqa: BLE001
            log.warning(f"Crew over WS failed: {e}")
            await ws.send_json({"type": "error", "message": str(e)})
        finally:
            await ws.close()

    return app
