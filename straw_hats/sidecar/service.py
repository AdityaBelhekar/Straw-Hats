"""HarnessService — the façade the sidecar API calls into.

Wraps the harness (providers, profiles, routing, Council engine, memory) behind
a small async interface. Construct it with real providers via
:meth:`from_settings`, or inject fakes directly for tests.
"""
from __future__ import annotations

from typing import Awaitable, Callable

from straw_hats.config.settings import CouncilConfig, StrawHatsSettings, save_config
from straw_hats.core.captain_router import CaptainRouter, RoutingDecision
from straw_hats.core.logging import get_logger
from straw_hats.features.cost import CostLedger, PriceBook
from straw_hats.features.cost import PlunderReport
from straw_hats.features.council import CouncilEngine, CouncilResult, CouncilStore
from straw_hats.features.council.memory import CouncilSummary
from straw_hats.features.crew import CrewEngine, CrewResult
from straw_hats.features.profiler import ModelProfile, ModelProfiler
from straw_hats.providers.registry import ProviderRegistry
from straw_hats.security.keystore import EncryptedKeystore

log = get_logger("straw_hats.sidecar.service")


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
