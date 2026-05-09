"""Captain Channel panel for the War Room."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Input, RichLog
from textual.reactive import reactive


class CaptainChannelPanel(Vertical):
    """Chat widget for communicating with the Captain."""

    def compose(self) -> ComposeResult:
        yield RichLog(id="chat-log", wrap=True, highlight=True, markup=True)
        yield Input(placeholder="Type your mission...", id="chat-input")

    def on_mount(self) -> None:
        chat = self.query_one("#chat-log", RichLog)
        chat.write("[bold green]🎖 Captain:[/bold green] Awaiting orders, Boss.")

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle user input."""
        msg = event.value.strip()
        if not msg:
            return
        event.input.clear()
        
        chat = self.query_one("#chat-log", RichLog)
        chat.write(f"\n[bold cyan]> {msg}[/bold cyan]")
        
        # TODO: Wire to real Gateway streaming later
        chat.write("[bold green]🎖 Captain:[/bold green] Message received. Let me process that.")
