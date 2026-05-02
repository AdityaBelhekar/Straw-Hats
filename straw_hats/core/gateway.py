"""Gateway — the central daemon that runs The Ship."""
from __future__ import annotations
from straw_hats.core.logging import get_logger, setup_logging
from straw_hats.core.session import SessionStore, SessionMessage
from straw_hats.core.agent import AgentConfig, AgentContext, AgentRole
from straw_hats.agents.captain import CaptainAgent
from straw_hats.providers.registry import ProviderRegistry
from straw_hats.config.settings import StrawHatsSettings, load_config

log = get_logger("straw_hats.core.gateway")


class Gateway:
    """The Ship's central runtime.

    Lifecycle: init → start → handle messages → stop
    """

    def __init__(self, settings: StrawHatsSettings | None = None) -> None:
        self.settings = settings or load_config()
        self.provider_registry = ProviderRegistry()
        self.session_store = SessionStore(self.settings.ship_dir / "state.db")
        self.captain: CaptainAgent | None = None
        self._running = False

    async def start(self) -> None:
        """Initialize all components and start the gateway."""
        setup_logging(debug=self.settings.debug)
        log.info("Starting The Ship gateway...")

        # Register providers
        for provider_config in self.settings.providers:
            self.provider_registry.register_provider(provider_config)

        # Initialize session store
        await self.session_store.initialize()

        # Create Captain
        captain_model = self.settings.crew.captain_model
        if self.provider_registry.has_model(captain_model):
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

    async def handle_message(self, content: str, channel: str = "cli", user_id: str = "default") -> str:
        """Process an incoming message and return the response.

        Flow: message → session → captain.act() → response → session
        """
        if not self.captain:
            return "[Error] No Captain available. Check your model configuration."

        # Get or create session
        session = await self.session_store.create_session(channel=channel, user_id=user_id)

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
            SessionMessage(role="assistant", content=response.content, agent_role="Captain"),
        )

        log.info(f"Message handled: {content[:50]}... → {response.content[:50]}...")
        return response.content

    async def stop(self) -> None:
        """Graceful shutdown."""
        log.info("Stopping gateway...")
        await self.session_store.close()
        self._running = False
        log.info("Gateway stopped")
