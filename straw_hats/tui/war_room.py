"""The War Room — main Textual TUI application."""
from __future__ import annotations
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Header, Footer, Static, Input, RichLog
from textual.binding import Binding
from straw_hats import __version__
from straw_hats.tui.panels.crew_status import CrewStatusPanel

class WarRoom(App):
    """The Ship's War Room — your crew operations dashboard."""

    TITLE = f"☠ THE SHIP v{__version__}"
    CSS = """
    Screen { layout: grid; grid-size: 3 2; grid-rows: 3fr 1fr; }
    #crew-panel { row-span: 1; column-span: 1; border: solid green; }
    #captain-panel { row-span: 1; column-span: 1; border: solid green; }
    #bounty-panel { row-span: 1; column-span: 1; border: solid green; }
    #crows-nest { row-span: 1; column-span: 3; border: solid green; }
    .panel-title { text-style: bold; color: $accent; }
    CrewMemberStatus { height: 2; margin-bottom: 1; }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("question_mark", "help", "Help"),
        Binding("l", "toggle_log", "Ship's Log"),
        Binding("b", "toggle_bounties", "Bounties"),
        Binding("c", "toggle_crows_nest", "Crow's Nest"),
        Binding("p", "parley", "Parley"),
        Binding("s", "status", "Status"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield CrewStatusPanel(id="crew-panel")
        yield Vertical(
            RichLog(id="chat-log", wrap=True, highlight=True, markup=True),
            Input(placeholder="Type your mission...", id="chat-input"),
            id="captain-panel",
        )
        yield Static("📋 BOUNTY BOARD\n\n[dim]No active bounties[/dim]", id="bounty-panel")
        yield RichLog(id="crows-nest", wrap=True, highlight=True, markup=True)
        yield Footer()

    def on_mount(self) -> None:
        nest = self.query_one("#crows-nest", RichLog)
        nest.write("🔭 CROW'S NEST — LIVE FEED")
        nest.write("Waiting for crew activity...")

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle user input in Captain Channel."""
        msg = event.value.strip()
        if not msg:
            return
        event.input.clear()
        chat = self.query_one("#chat-log", RichLog)
        chat.write(f"[bold cyan]> {msg}[/bold cyan]")
        # TODO: Wire to Gateway.handle_message() in later integration
        chat.write("[bold green]🎖 Captain:[/bold green] Message received. Processing...")

    def action_help(self) -> None:
        self.notify("Shortcuts: q=quit, l=log, b=bounties, c=crow's nest, p=parley, s=status")

    def action_toggle_log(self) -> None:
        self.notify("Ship's Log toggle — not yet implemented")

    def action_toggle_bounties(self) -> None:
        self.notify("Bounty Board toggle — not yet implemented")

    def action_toggle_crows_nest(self) -> None:
        self.notify("Crow's Nest toggle — not yet implemented")

    def action_parley(self) -> None:
        self.notify("Parley — not yet implemented")

    def action_status(self) -> None:
        self.notify("Status summary — not yet implemented")
