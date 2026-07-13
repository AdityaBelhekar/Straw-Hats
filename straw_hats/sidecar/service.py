"""HarnessService — the façade the sidecar API calls into.

Wraps the harness (providers, profiles, routing, Council engine, memory) behind
a small async interface. Construct it with real providers via
:meth:`from_settings`, or inject fakes directly for tests.
"""
from __future__ import annotations

from typing import Awaitable, Callable

from straw_hats.config.settings import (
    CouncilConfig,
    MCPServerConfig,
    StrawHatsSettings,
    save_config,
)
from straw_hats.core.agent import AgentRole
from straw_hats.core.captain_router import CaptainRouter, RoutingDecision
from straw_hats.core.logging import get_logger
from straw_hats.features.dead_reckoning import DeadReckoningEngine, DegradationLevel
from straw_hats.features.fleet import FleetManager
from straw_hats.features.cost import CostLedger, PriceBook
from straw_hats.features.cost import PlunderReport
from straw_hats.features.council import CouncilEngine, CouncilResult, CouncilStore
from straw_hats.features.council.memory import CouncilSummary
from straw_hats.features.crew import CrewEngine, CrewResult
from straw_hats.features.profiler import ModelProfile, ModelProfiler
from straw_hats.providers.registry import ProviderRegistry
from straw_hats.security.keystore import EncryptedKeystore
from straw_hats.security.skill_vetting import SkillVetter
from straw_hats.skills.registry import SkillRegistry
from straw_hats.tools.browser import BrowserNavigateTool, BrowserScreenshotTool
from straw_hats.tools.code_exec import CodeExecuteTool
from straw_hats.tools.filesystem import (
    FileEditTool,
    FileListTool,
    FileReadTool,
    FileWriteTool,
)
from straw_hats.tools.shell import ShellExecuteTool, ShellReadonlyTool
from straw_hats.tools.web_search import WebSearchTool
from straw_hats.tools.write_skill import WriteSkillTool

log = get_logger("straw_hats.sidecar.service")

# The catalog of tools the harness can grant to agents, grouped by risk
# category so the permissions UI can surface how dangerous each one is.
# (name, description, category) is read straight off the class attributes.
_TOOL_CLASSES: dict[str, list] = {
    "filesystem": [FileReadTool, FileWriteTool, FileEditTool, FileListTool],
    "execution": [CodeExecuteTool, ShellExecuteTool, ShellReadonlyTool],
    "web": [WebSearchTool, BrowserNavigateTool, BrowserScreenshotTool],
    "skills": [WriteSkillTool],
}
TOOL_CATALOG: list[dict] = [
    {
        "name": cls.name,
        "description": cls.description,
        "category": category,
    }
    for category, classes in _TOOL_CLASSES.items()
    for cls in classes
]


class HarnessService:
    def __init__(
        self,
        *,
        settings: StrawHatsSettings | None = None,
        registry: ProviderRegistry | None = None,
        profiles: dict[str, ModelProfile] | None = None,
        store: CouncilStore | None = None,
        captain_model: str | None = None,
        keystore: EncryptedKeystore | None = None,
    ) -> None:
        self.settings = settings or StrawHatsSettings()
        self.registry = registry or ProviderRegistry()
        self.profiles = profiles or {}
        self.store = store
        self._keystore = keystore
        self._skill_registry: SkillRegistry | None = None
        self._fleet: FleetManager | None = None
        self.council: CouncilConfig = self.settings.council
        self.captain_model = (
            captain_model or self.settings.resolved_captain_model or ""
        )
        self.pricebook = PriceBook()
        # One ledger for the process so plunder/cost totals accumulate.
        self.cost_ledger = CostLedger(pricebook=self.pricebook, config=self.settings.cost)
        self.router = CaptainRouter(
            routing=self.settings.routing,
            council=self.council,
            captain_model=self.captain_model,
        )

    # -- construction ------------------------------------------------------

    @classmethod
    def from_settings(cls, settings: StrawHatsSettings) -> "HarnessService":
        """Build a service with real providers + cached profiles from config."""
        registry = ProviderRegistry()
        for provider in settings.providers:
            if provider.enabled:
                registry.register_provider(provider)

        profiler = ModelProfiler()
        profiles: dict[str, ModelProfile] = {}
        for model in registry.list_models():
            cached = profiler.get_cached(model)
            if cached is not None:
                profiles[model] = cached

        store: CouncilStore | None = None
        if settings.memory.council_memory:
            store = CouncilStore(db_path=settings.ship_dir / "councils.db")

        captain = settings.resolved_captain_model
        if settings.captain.mode == "auto" and profiles:
            captain = ModelProfiler.select_captain(profiles) or captain

        return cls(
            settings=settings,
            registry=registry,
            profiles=profiles,
            store=store,
            captain_model=captain,
        )

    async def startup(self) -> None:
        if self.store is not None:
            await self.store.initialize()

    async def shutdown(self) -> None:
        if self.store is not None:
            await self.store.close()

    # -- models + routing --------------------------------------------------

    def list_models(self) -> list[dict]:
        models = []
        for model in self.registry.list_models():
            profile = self.profiles.get(model)
            models.append(
                {
                    "model": model,
                    "is_captain": model == self.captain_model,
                    "profile": profile.model_dump() if profile else None,
                }
            )
        return models

    def classify(self, prompt: str) -> RoutingDecision:
        return self.router.route(prompt)

    # -- council -----------------------------------------------------------

    def make_engine(self) -> CouncilEngine:
        """A fresh engine per council (isolates the live-event hook)."""
        return CouncilEngine(
            self.registry,
            captain_model=self.captain_model,
            council=self.council,
            cost_ledger=self.cost_ledger,
            profiles=self.profiles,
            pricebook=self.pricebook,
            store=self.store,
        )

    async def run_council(
        self,
        prompt: str,
        on_event: Callable[[dict], Awaitable[None]] | None = None,
    ) -> CouncilResult:
        return await self.make_engine().run(prompt, on_event=on_event)

    def make_crew_engine(self) -> CrewEngine:
        """A fresh crew engine; escalations reuse a council engine."""
        return CrewEngine(
            self.registry,
            captain_model=self.captain_model,
            cost_ledger=self.cost_ledger,
            profiles=self.profiles,
            pricebook=self.pricebook,
            council_engine=self.make_engine(),
        )

    async def run_crew(
        self,
        prompt: str,
        on_event: Callable[[dict], Awaitable[None]] | None = None,
    ) -> CrewResult:
        return await self.make_crew_engine().run(prompt, on_event=on_event)

    # -- memory ------------------------------------------------------------

    async def recent_councils(self, limit: int = 20) -> list[CouncilSummary]:
        if self.store is None:
            return []
        return await self.store.recent(limit)

    async def get_council(self, council_id: str) -> CouncilResult | None:
        if self.store is None:
            return None
        return await self.store.get(council_id)

    async def search_councils(self, query: str, limit: int = 10) -> list[CouncilSummary]:
        if self.store is None:
            return []
        return await self.store.search(query, limit)

    # -- cost --------------------------------------------------------------

    def plunder_report(self) -> PlunderReport:
        return self.cost_ledger.plunder_report()

    def cost_summary(self) -> dict:
        return {
            "total_spent": self.cost_ledger.total_usd(),
            "monthly_budget": self.settings.cost.monthly_budget,
            "over_budget": self.cost_ledger.monthly_over_budget(),
            "per_council_cap": self.settings.cost.per_council_cap,
        }

    # -- skills ------------------------------------------------------------

    @property
    def skill_registry(self) -> SkillRegistry:
        """Lazily discovered skills (builtin + user + workspace)."""
        if self._skill_registry is None:
            reg = SkillRegistry(project_root=self.settings.ship_dir.parent)
            reg.load_all()
            self._skill_registry = reg
        return self._skill_registry

    @staticmethod
    def _skill_summary(skill) -> dict:
        fm = skill.frontmatter
        return {
            "name": fm.name,
            "version": fm.version,
            "description": fm.description,
            "roles": fm.roles,
            "tags": fm.tags,
            "source": skill.source,
        }

    def list_skills(self) -> list[dict]:
        return [self._skill_summary(s) for s in self.skill_registry.list_all()]

    def search_skills(self, query: str) -> list[dict]:
        return [self._skill_summary(s) for s in self.skill_registry.search(query)]

    def get_skill(self, name: str) -> dict | None:
        skill = self.skill_registry.get(name)
        if skill is None:
            return None
        is_safe, warnings = SkillVetter().vet(skill)
        return {
            **self._skill_summary(skill),
            "body": skill.body,
            "path": str(skill.path),
            "vetting": {"is_safe": is_safe, "warnings": warnings},
        }

    async def create_skill(
        self,
        *,
        skill_name: str,
        description: str,
        body: str,
        roles: list[str] | None = None,
        tags: list[str] | None = None,
    ) -> dict:
        """Create a user skill via WriteSkillTool, vet it, and register it."""
        result = await WriteSkillTool().execute(
            skill_name=skill_name,
            description=description,
            body=body,
            agent_role="Captain",
            roles=roles or [],
            tags=tags or [],
        )
        if not result.success:
            return {"ok": False, "error": result.error}

        # Reload so the new skill shows up, then vet it for the UI.
        self._skill_registry = None
        vetting = None
        skill = self.skill_registry.get(skill_name)
        if skill is not None:
            is_safe, warnings = SkillVetter().vet(skill)
            vetting = {"is_safe": is_safe, "warnings": warnings}
        return {
            "ok": True,
            "path": result.metadata.get("path"),
            "name": skill_name,
            "vetting": vetting,
        }

    # -- tools & permissions -----------------------------------------------

    @staticmethod
    def agent_roles() -> list[str]:
        return [r.value for r in AgentRole]

    def list_tools(self) -> list[dict]:
        """Tool catalog with each tool's per-role permission (empty = all)."""
        perms = self.settings.tools.permissions
        return [
            {**entry, "allowed_roles": perms.get(entry["name"], [])}
            for entry in TOOL_CATALOG
        ]

    def set_tool_permission(self, name: str, roles: list[str]) -> dict:
        """Grant a tool to specific roles (empty list = all roles), persist."""
        valid = {t["name"] for t in TOOL_CATALOG}
        if name not in valid:
            return {"ok": False, "error": f"unknown tool: {name}"}
        allowed = {r.value for r in AgentRole}
        roles = [r for r in roles if r in allowed]
        perms = dict(self.settings.tools.permissions)
        if roles:
            perms[name] = roles
        else:
            perms.pop(name, None)
        self._persist(tools={"permissions": perms})
        return {"ok": True, "name": name, "allowed_roles": roles}

    # -- MCP servers -------------------------------------------------------

    def list_mcp_servers(self) -> list[dict]:
        return [s.model_dump(mode="json") for s in self.settings.mcp.servers]

    def save_mcp_server(self, server: dict) -> dict:
        """Add or replace an MCP server by name, persist to helm.yaml."""
        try:
            cfg = MCPServerConfig(**server)
        except Exception as e:  # noqa: BLE001 — bad input → 200 with error
            return {"ok": False, "error": f"invalid server: {e}"}
        servers = [s for s in self.settings.mcp.servers if s.name != cfg.name]
        servers.append(cfg)
        self._persist(mcp={"servers": [s.model_dump(mode="json") for s in servers]})
        return {"ok": True, "server": cfg.model_dump(mode="json")}

    def remove_mcp_server(self, name: str) -> dict:
        servers = [s for s in self.settings.mcp.servers if s.name != name]
        self._persist(mcp={"servers": [s.model_dump(mode="json") for s in servers]})
        return {"ok": True, "removed": name}

    def _persist(self, **blocks: dict) -> None:
        """Rebuild settings with *blocks* merged in and save to helm.yaml."""
        data = self.settings.model_dump(mode="json", exclude={"base_dir"})
        for key, value in blocks.items():
            data[key] = value
        self.settings = StrawHatsSettings(**data)
        try:
            save_config(self.settings)
        except Exception as e:  # noqa: BLE001 — persistence failure shouldn't 500
            log.warning(f"Failed to persist config: {e}")

    # -- fleet (multi-project) ---------------------------------------------

    @property
    def fleet(self) -> FleetManager:
        if self._fleet is None:
            self._fleet = FleetManager()
        return self._fleet

    def list_ships(self) -> list[dict]:
        return [
            {"name": s.name, "path": str(s.path), "active": s.active}
            for s in self.fleet.list_ships()
        ]

    def create_ship(self, name: str) -> dict:
        name = (name or "").strip()
        if not name or "/" in name or "\\" in name:
            return {"ok": False, "error": "invalid ship name"}
        ship = self.fleet.create_ship(name)
        return {"ok": True, "name": ship.name, "path": str(ship.path)}

    def switch_ship(self, name: str) -> dict:
        try:
            self.fleet.switch_ship(name)
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "active": name}

    # -- dead reckoning (degraded mode) ------------------------------------

    async def reckoning(self) -> dict:
        """One-shot provider health check → current degradation level (§21)."""
        engine = DeadReckoningEngine(self.registry)
        await engine._check_health()
        healthy = sum(1 for v in engine._provider_health.values() if v)
        total = len(engine._provider_health)
        return {
            "level": engine.level.value,
            "level_name": engine.level.name,
            "degraded": engine.level != DegradationLevel.FULL,
            "healthy": healthy,
            "total": total,
            "banner": engine.get_banner(),
        }

    # -- keystore ----------------------------------------------------------

    @property
    def keystore(self) -> EncryptedKeystore:
        # Created lazily so tests that never touch keys don't write files.
        if self._keystore is None:
            self._keystore = EncryptedKeystore(base_dir=self.settings.ship_dir)
        return self._keystore

    def list_providers(self) -> list[dict]:
        return [
            {
                "name": p.name,
                "models": p.models,
                "endpoint": p.endpoint,
                "has_key": self.keystore.has(p.name),
            }
            for p in self.settings.providers
        ]

    def set_provider_key(self, name: str, secret: str) -> None:
        self.keystore.set(name, secret)

    # -- config ------------------------------------------------------------

    def get_config(self) -> dict:
        """Config for the UI — no secrets (keys live in the keystore)."""
        s = self.settings
        return {
            "theme": s.theme,
            "version": s.version,
            "captain": s.captain.model_dump(),
            "judge": s.judge.model_dump(),
            "routing": s.routing.model_dump(),
            "council": s.council.model_dump(),
            "cost": s.cost.model_dump(),
            "memory": s.memory.model_dump(),
            "execution": s.execution.model_dump(),
        }

    # Only these top-level blocks may be edited from the UI.
    _EDITABLE = {"theme", "captain", "judge", "routing", "council", "cost"}

    def update_config(self, patch: dict) -> dict:
        """Apply a partial config update, persist to helm.yaml, and re-read."""
        data = self.settings.model_dump(mode="json", exclude={"base_dir"})
        for key, value in patch.items():
            if key not in self._EDITABLE:
                continue
            if isinstance(value, dict) and isinstance(data.get(key), dict):
                data[key].update(value)
            else:
                data[key] = value
        self.settings = StrawHatsSettings(**data)
        self.council = self.settings.council
        self.router = CaptainRouter(
            routing=self.settings.routing,
            council=self.council,
            captain_model=self.captain_model,
        )
        try:
            save_config(self.settings)
        except Exception as e:  # noqa: BLE001 — persistence failure shouldn't 500
            log.warning(f"Failed to persist config: {e}")
        return self.get_config()
