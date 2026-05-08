"""CLI channel — primary terminal interface for The Ship."""
from __future__ import annotations

import asyncio
from typing import Awaitable, Callable

from rich.console import Console
from rich.prompt import Prompt

from straw_hats.channels.base import BaseChannel, IncomingMessage, OutgoingMessage
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.channels.cli")
console = Console()

# All recognised slash commands with descriptions shown by /help
SPECIAL_COMMANDS: dict[str, str] = {
    "/help": "Show available commands",
    "/status": "Show crew status",
    "/bounties": "Show bounty board",
    "/log": "Show ship's log",
    "/parley <agent>": "Direct conversation with an agent",
    "/sos": "Trigger SOS manually",
    "/quit": "Exit the CLI",
}

# Commands that are currently implemented (others return a polite notice)
_HANDLED_COMMANDS = {"/quit", "/help"}


class CLIChannel(BaseChannel):
    """Interactive terminal channel with Rich prompt and slash-command support.

    Flow::

        CLIChannel.set_handler(gateway.handle_incoming)
        await CLIChannel.start()   # blocking event loop
        # user types → IncomingMessage → handler → OutgoingMessage → send()
    """

    name = "cli"

    def __init__(self) -> None:
        self._handler: Callable[[IncomingMessage], Awaitable[None]] | None = None
        self._running = False

    # ------------------------------------------------------------------
    # BaseChannel interface
    # ------------------------------------------------------------------

    def set_handler(
        self, handler: Callable[[IncomingMessage], Awaitable[None]]
    ) -> None:
        """Register the inbound message handler (typically Gateway.handle_incoming)."""
        self._handler = handler

    async def start(self) -> None:
        """Start the blocking interactive prompt loop.

        Uses ``asyncio.to_thread`` so the blocking Rich prompt doesn't starve
        the event loop while the crew is thinking.
        """
        self._running = True
        console.print(
            "\n[bold green]⚓ The Ship is ready. Type your mission.[/bold green]"
        )
        console.print("[dim]Type /help for commands, /quit to exit[/dim]\n")

        while self._running:
            try:
                user_input: str = await asyncio.to_thread(
                    Prompt.ask, "[bold green][ship][/bold green]"
                )
                user_input = user_input.strip()

                if not user_input:
                    continue

                # --- Slash-command handling ---
                if user_input.startswith("/"):
                    await self._handle_slash(user_input)
                    continue

                # --- Route regular text to Gateway ---
                if self._handler:
                    msg = IncomingMessage(
                        channel="cli",
                        user_id="local",
                        content=user_input,
                    )
                    await self._handler(msg)

            except (KeyboardInterrupt, EOFError):
                console.print("\n[dim]Anchoring...[/dim]")
                self._running = False
                break

    async def stop(self) -> None:
        """Signal the prompt loop to terminate on next iteration."""
        self._running = False

    async def send(self, message: OutgoingMessage) -> None:
        """Print a crew response to the terminal."""
        console.print(f"\n{message.content}\n")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _handle_slash(self, command: str) -> None:
        """Dispatch a slash command entered by the user."""
        # Normalise: strip args for command matching (/parley bosun → /parley)
        base_cmd = command.split()[0].lower()

        if base_cmd == "/quit":
            console.print("[dim]Anchoring the ship... fair winds! ☠[/dim]")
            self._running = False

        elif base_cmd == "/help":
            console.print("\n[bold yellow]📜 Available Commands[/bold yellow]")
            for cmd, desc in SPECIAL_COMMANDS.items():
                console.print(f"  [cyan]{cmd:<20}[/cyan] {desc}")
            console.print()

        else:
            console.print(
                f"[yellow]Command '[bold]{command}[/bold]' is not yet implemented. "
                f"Coming in a future phase.[/yellow]"
            )
