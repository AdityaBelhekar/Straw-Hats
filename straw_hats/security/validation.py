"""Inter-crew message validation."""
from __future__ import annotations
import hashlib, hmac, secrets
from pydantic import BaseModel
from straw_hats.core.agent import AgentRole
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.security.validation")

class CrewMessage(BaseModel):
    from_agent: AgentRole
    to_agent: AgentRole | None  # None = broadcast
    content: str
    signature: str = ""  # HMAC signature

class MessageValidator:
    """Validates inter-crew messages to prevent impersonation."""

    def __init__(self) -> None:
        self._secret = secrets.token_hex(32)

    def sign_message(self, msg: CrewMessage) -> CrewMessage:
        """Sign a message with HMAC."""
        payload = f"{msg.from_agent.value}:{msg.content}"
        msg.signature = hmac.new(
            self._secret.encode(), payload.encode(), hashlib.sha256
        ).hexdigest()
        return msg

    def validate_message(self, msg: CrewMessage) -> bool:
        """Verify message signature. Returns False if tampered/impersonated."""
        payload = f"{msg.from_agent.value}:{msg.content}"
        expected = hmac.new(
            self._secret.encode(), payload.encode(), hashlib.sha256
        ).hexdigest()
        valid = hmac.compare_digest(msg.signature, expected)
        if not valid:
            log.warning(f"⚠ Invalid message signature from {msg.from_agent.value}")
        return valid
