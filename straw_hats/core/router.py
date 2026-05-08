"""Message router — routes incoming messages to the correct crew member."""
from __future__ import annotations

import re

from straw_hats.channels.base import IncomingMessage
from straw_hats.core.agent import AgentRole
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.core.router")

# Pre-built lookup: lowercase role name → AgentRole enum value
_ROLE_BY_NAME: dict[str, AgentRole] = {
    role.value.lower(): role for role in AgentRole
}


class MessageRouter:
    """Determines which agent should handle an incoming message.

    Routing priority (first match wins):

    1. **@mention** — ``@bosun do X`` → ``AgentRole.BOSUN``
    2. **Channel-specific single-agent config** — if the originating channel
       is configured to route exclusively to one agent, use that agent.
    3. **Default** — Captain handles everything else.

    Args:
        channel_agent_map: Optional mapping of ``channel_name → [role_name, …]``.
                           When a channel maps to exactly one role, all messages
                           from that channel are routed there without requiring a
                           @mention. Example::

                               {"slack": ["Purser"], "telegram": ["Captain"]}
    """

    def __init__(
        self, channel_agent_map: dict[str, list[str]] | None = None
    ) -> None:
        self._channel_map: dict[str, list[str]] = channel_agent_map or {}

    def route(self, message: IncomingMessage) -> AgentRole:
        """Return the ``AgentRole`` that should handle *message*.

        Args:
            message: Normalized inbound message from any channel.

        Returns:
            The target ``AgentRole``. Never raises — falls back to CAPTAIN.
        """
        # 1 — @mention routing (case-insensitive)
        mention_match = re.search(r"@(\w+)", message.content)
        if mention_match:
            mentioned = mention_match.group(1).lower()
            role = _ROLE_BY_NAME.get(mentioned)
            if role is not None:
                log.info(f"Routed to {role.value} via @mention (@{mentioned})")
                return role
            else:
                log.debug(
                    f"@{mentioned} is not a known agent role — falling through"
                )

        # 2 — Channel-specific single-agent routing
        allowed = self._channel_map.get(message.channel, [])
        if len(allowed) == 1:
            role = _ROLE_BY_NAME.get(allowed[0].lower())
            if role is not None:
                log.info(
                    f"Routed to {role.value} via channel map ({message.channel})"
                )
                return role

        # 3 — Default: Captain
        log.info("Routed to Captain (default)")
        return AgentRole.CAPTAIN
