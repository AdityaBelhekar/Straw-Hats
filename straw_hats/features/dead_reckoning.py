"""Dead Reckoning — graceful degradation when providers fail."""
from __future__ import annotations
import asyncio
from enum import IntEnum
from straw_hats.providers.registry import ProviderRegistry
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.dead_reckoning")

class DegradationLevel(IntEnum):
    FULL = 0        # All providers available
    REDUCED = 1     # Some providers down → consolidate roles
    LOCAL_ONLY = 2  # Only Ollama available
    CAPTAIN_ONLY = 3 # One model available → solo mode
    PORT = 4        # No models → read-only mode

class DeadReckoningEngine:
    """Monitors provider health and manages degradation levels."""

    HEALTH_CHECK_INTERVAL = 60  # seconds

    def __init__(self, provider_registry: ProviderRegistry) -> None:
        self.registry = provider_registry
        self.level = DegradationLevel.FULL
        self._provider_health: dict[str, bool] = {}
        self._running = False
        self._queued_tasks: list[dict] = []  # Tasks queued for when back online

    async def start(self) -> None:
        """Start health monitoring loop."""
        self._running = True
        while self._running:
            await self._check_health()
            await asyncio.sleep(self.HEALTH_CHECK_INTERVAL)

    async def stop(self) -> None:
        self._running = False

    async def _check_health(self) -> None:
        """Ping each provider and update degradation level."""
        models = self.registry.list_models()
        healthy = 0
        total = len(models) if models else 0

        for model in models:
            try:
                provider = self.registry.get_provider(model)
                is_healthy = await provider.test_connection()
                self._provider_health[model] = is_healthy
                if is_healthy:
                    healthy += 1
            except Exception:
                self._provider_health[model] = False

        # Determine level
        old_level = self.level
        if total == 0 or healthy == 0:
            self.level = DegradationLevel.PORT
        elif healthy == 1:
            self.level = DegradationLevel.CAPTAIN_ONLY
        elif healthy <= total // 2:
            self.level = DegradationLevel.REDUCED
        else:
            self.level = DegradationLevel.FULL

        if self.level != old_level:
            log.warning(f"⚠ Dead Reckoning: Level changed to {self.level.name} ({healthy}/{total} models healthy)")

    def get_banner(self) -> str | None:
        """Return TUI banner text if degraded, None if fully operational."""
        if self.level == DegradationLevel.FULL:
            return None
        healthy = sum(1 for v in self._provider_health.values() if v)
        total = len(self._provider_health)
        return (
            f"⚠ DEAD RECKONING MODE — Level {self.level.value}: {self.level.name}\n"
            f"Models available: {healthy}/{total} | "
            f"Queued tasks: {len(self._queued_tasks)}"
        )

    def queue_task(self, task: dict) -> None:
        """Queue a task for when providers are back online (PORT mode)."""
        self._queued_tasks.append(task)

    def get_queued_tasks(self) -> list[dict]:
        return self._queued_tasks
