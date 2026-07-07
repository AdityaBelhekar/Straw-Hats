"""Gateway — the central daemon that runs The Ship."""
from __future__ import annotations

from straw_hats.channels.base import IncomingMessage, OutgoingMessage
from straw_hats.core.agent import AgentConfig, AgentContext, AgentRole
from straw_hats.core.captain_router import CaptainRouter, RoutingDecision
from straw_hats.core.logging import get_logger, setup_logging
from straw_hats.core.router import MessageRouter
from straw_hats.core.session import SessionMessage, SessionStore
from straw_hats.agents.captain import CaptainAgent
from straw_hats.providers.registry import ProviderRegistry
from straw_hats.config.settings import StrawHatsSettings, load_config

log = get_logger("straw_hats.core.gateway")


class Gateway:
    """The Ship's central runtime.

    Lifecycle: init → start → handle messages → stop

    Two entry points for messages:
    - ``handle_message(content, channel, user_id)`` — simple string-in / string-out
      (used by the ``ship chat`` CLI command and tests).
    - ``handle_incoming(message: IncomingMessage)`` — channel-aware entry point
      used by ``CLIChannel`` and other channel objects; routes via ``MessageRouter``
      and sends ``OutgoingMessage`` back through the originating channel.
    """

    def __init__(self, settings: StrawHatsSettings | None = None) -> None:
        self.settings = settings or load_config()
        self.provider_registry = ProviderRegistry()
        self.session_store = SessionStore(self.settings.ship_dir / "state.db")
        self.router = MessageRouter()
        self.captain_router = CaptainRouter(
            routing=self.settings.routing,
            council=self.settings.council,
            captain_model=self.settings.resolved_captain_model,
        )
        self.captain: CaptainAgent | None = None
        self._running = False
        # Registered channels — name → channel instance (set externally if needed)
        self._channels: dict[str, object] = {}

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """Initialize all components and start the gateway."""
        setup_logging(debug=self.settings.debug)
        log.info("Starting The Ship gateway…")

        # Register providers
        for provider_config in self.settings.providers:
            self.provider_registry.register_provider(provider_config)

        # Initialize session store
        await self.session_store.initialize()

        # Create Captain
        captain_model = self.settings.resolved_captain_model
        if captain_model and self.provider_registry.has_model(captain_model):
            provider = self.provider_registry.get_provider(captain_model)
            self.captain = CaptainAgent(
                config=AgentConfig(role=AgentRole.CAPTAIN, model=captain_model),
                provider=provider,
            )
            log.info(f"Captain ready with model: {captain_model}")
        else:
            log.warning(f"Captain model '{captain_model}' not found in providers")

        self._running = True
        log.info("Gateway started successfully ☠")

    async def stop(self) -> None:
        """Graceful shutdown."""
        log.info("Stopping gateway…")
        await self.session_store.close()
        self._running = False
        log.info("Gateway stopped")

    # ------------------------------------------------------------------
    # Message handling
    # ------------------------------------------------------------------

    def classify_path(self, content: str) -> RoutingDecision:
        """Classify *content* into a Quick / Crew / Council handling path."""
        return self.captain_router.route(content)

    async def handle_message(
        self,
        content: str,
        channel: str = "cli",
        user_id: str = "default",
    ) -> str:
        """Process an incoming message and return the response string.

        Simple string-in / string-out interface used by ``ship chat`` and tests.

        Flow: message → session → captain.act() → response → session
        """
        if not self.captain:
            return "[Error] No Captain available. Check your model configuration."

        # Classify the handling path (Quick / Crew / Council) and strip any
        # force prefix. Full per-path dispatch arrives with the Council/Crew
        # engines; for now the Captain handles the (cleaned) prompt directly.
        decision = self.classify_path(content)
        content = decision.prompt
        log.info(f"Path: {decision.path.value} — {decision.reason}")

        # Get or create session
        session = await self.session_store.create_session(
            channel=channel, user_id=user_id
        )

        # Store user message
        await self.session_store.add_message(
            session.id, SessionMessage(role="user", content=content)
        )

        # Captain responds
        context = AgentContext(task=content, project_name=self.settings.name)
        response = await self.captain.act(content, context)

        # Store response
        await self.session_store.add_message(
            session.id,
            SessionMessage(
                role="assistant",
                content=response.content,
                agent_role="Captain",
            ),
        )

        log.info(f"Message handled: {content[:50]}… → {response.content[:50]}…")
        return response.content

    async def handle_incoming(self, message: IncomingMessage) -> None:
        """Channel-aware message handler used by CLIChannel and other channels.

        Routes the message via ``MessageRouter``, dispatches to the correct
        agent (currently always Captain), and sends the response back through
        the originating channel if one is registered.

        Args:
            message: Normalized ``IncomingMessage`` from any channel.
        """
        # Route to the right agent role
        target_role = self.router.route(message)
        log.debug(f"Routing '{message.content[:40]}' → {target_role.value}")

        # For now, Captain handles all — future phases will dispatch per role
        response_text = await self.handle_message(
            content=message.content,
            channel=message.channel,
            user_id=message.user_id,
        )

        # Send response back via the originating channel (if registered)
        channel_obj = self._channels.get(message.channel)
        if channel_obj is not None:
            out = OutgoingMessage(
                channel=message.channel,
                user_id=message.user_id,
                content=f"🎖 [Captain] {response_text}",
            )
            await channel_obj.send(out)  # type: ignore[attr-defined]
        else:
            # No channel registered (e.g. direct handle_message call) — no-op
            log.debug(f"No channel registered for '{message.channel}', skipping send")

    def register_channel(self, channel: object) -> None:
        """Register a channel instance so handle_incoming can send replies back.

        Args:
            channel: Any ``BaseChannel`` instance. Stored by ``channel.name``.
        """
        name = getattr(channel, "name", None)
        if name:
            self._channels[name] = channel
            log.debug(f"Channel '{name}' registered with gateway")
