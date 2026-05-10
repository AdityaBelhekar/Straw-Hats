"""The War Room — main Textual TUI application."""
from __future__ import annotations
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Header, Footer, Static, Input, RichLog
from textual.binding import Binding
from straw_hats import __version__
from straw_hats.tui.panels.crew_status import CrewStatusPanel
from straw_hats.tui.panels.captain_channel import CaptainChannelPanel
from straw_hats.tui.panels.crows_nest import CrowsNestPanel
from straw_hats.tui.panels.bounty_board import BountyBoardPanel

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
        yield CaptainChannelPanel(id="captain-panel")
        yield BountyBoardPanel(id="bounty-panel")
        yield CrowsNestPanel(id="crows-nest")
        yield Footer()

    def action_help(self) -> None:
        self.notify("Shortcuts: q=quit, l=log, b=bounties, c=crow's nest, p=parley, s=status")

    def action_toggle_log(self) -> None:
        self.notify("Ship's Log toggle — not yet implemented")

    def action_toggle_bounties(self) -> None:
        # TODO: Implement focus toggle or overlay logic for Bounty Board
        self.notify("Bounty Board toggled")

    def action_toggle_crows_nest(self) -> None:
        self.notify("Crow's Nest toggle — not yet implemented")

    def action_parley(self) -> None:
        self.notify("Parley — not yet implemented")

    def action_status(self) -> None:
        self.notify("Status summary — not yet implemented")
