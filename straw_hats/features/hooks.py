"""Event hooks — lifecycle callbacks for extensibility."""
from __future__ import annotations
from typing import Callable, Awaitable, Any
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.hooks")

# Supported lifecycle events
HOOK_EVENTS = [
    "on_message",           # Every incoming message
    "on_tool_call",         # Before/after any tool execution
    "on_mutiny",            # When disagreement is filed
    "on_sos",               # When SOS is triggered
    "on_bounty_complete",   # When a task finishes
    "on_shore_leave_complete",  # When background work finishes
]

class HookRegistry:
    """Plugin-style hook system for lifecycle events."""

    def __init__(self) -> None:
        self._hooks: dict[str, list[Callable[..., Awaitable[Any]]]] = {e: [] for e in HOOK_EVENTS}

    def register(self, event: str, callback: Callable[..., Awaitable[Any]]) -> None:
        if event not in self._hooks:
            raise ValueError(f"Unknown event: {event}. Valid: {HOOK_EVENTS}")
        self._hooks[event].append(callback)
        log.info(f"Hook registered: {event} → {callback.__name__}")

    async def fire(self, event: str, **kwargs) -> None:
        """Fire all hooks for an event."""
        for hook in self._hooks.get(event, []):
            try:
                await hook(**kwargs)
            except Exception as e:
                log.error(f"Hook error on {event}: {e}")

    def list_hooks(self) -> dict[str, int]:
        return {event: len(hooks) for event, hooks in self._hooks.items()}
