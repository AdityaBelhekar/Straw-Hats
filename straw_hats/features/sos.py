"""SOS Mode — distress signals when crew is stuck."""
from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel, Field
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.sos")

class SOSContext(BaseModel):
    mission: str
    stuck_on: str
    attempts: list[str] = Field(default_factory=list)  # What was tried
    errors: list[str] = Field(default_factory=list)
    suggestion: str = ""  # What crew thinks user needs to do
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class SOSDetector:
    """Monitors for stuck states and fires SOS."""

    def __init__(self, stuck_threshold: int = 3, loop_threshold: int = 5) -> None:
        self.stuck_threshold = stuck_threshold
        self.loop_threshold = loop_threshold
        self._error_counts: dict[str, int] = {}  # error_hash -> count
        self._tool_history: list[str] = []  # recent tool calls
        self._sos_handler = None

    def set_handler(self, handler) -> None:
        """Set the callback for when SOS fires."""
        self._sos_handler = handler

    def record_error(self, error: str, mission: str = "") -> bool:
        """Record an error. Returns True if SOS should fire."""
        key = error[:100]  # Normalize
        self._error_counts[key] = self._error_counts.get(key, 0) + 1
        if self._error_counts[key] >= self.stuck_threshold:
            log.warning(f"🆘 SOS: Same error {self.stuck_threshold}+ times: {error[:50]}...")
            return True
        return False

    def record_tool_call(self, tool_name: str) -> bool:
        """Record a tool call. Returns True if loop detected."""
        self._tool_history.append(tool_name)
        if len(self._tool_history) >= self.loop_threshold:
            recent = self._tool_history[-self.loop_threshold:]
            if len(set(recent)) == 1:  # All same tool
                log.warning(f"🆘 SOS: Loop detected — {tool_name} called {self.loop_threshold}x")
                return True
        return False

    def reset(self) -> None:
        self._error_counts.clear()
        self._tool_history.clear()

    def format_sos_message(self, context: SOSContext) -> str:
        attempts_str = "\n".join(f"  • {a}" for a in context.attempts)
        errors_str = "\n".join(f"  • {e}" for e in context.errors[-3:])
        return (
            f"🆘 SOS FROM THE SHIP\n{'━' * 30}\n"
            f"Mission: {context.mission}\nStuck on: {context.stuck_on}\n\n"
            f"What was tried:\n{attempts_str}\n\n"
            f"Errors:\n{errors_str}\n\n"
            f"Suggestion: {context.suggestion}\n\n"
            f"To resume: reply with instructions or 'ship sos resolve'"
        )
