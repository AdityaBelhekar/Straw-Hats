"""Bounty Board TUI Panel."""
from textual.app import ComposeResult
from textual.widgets import DataTable, Static
from textual.containers import Vertical
from straw_hats.features.bounty_board import BountyBoard, BountyStatus
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.tui.panels.bounty_board")

class BountyBoardPanel(Vertical):
    """Panel displaying the persistent bounty board."""

    def compose(self) -> ComposeResult:
        yield Static("📋 BOUNTY BOARD", classes="panel-title")
        yield DataTable(id="bounty-table")

    async def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("ID", "Mission", "Assignee", "Status", "Pri")
        self.set_interval(5.0, self.refresh_bounties)
        await self.refresh_bounties()

    async def refresh_bounties(self) -> None:
        board = BountyBoard()
        await board.initialize()
        bounties = await board.list_bounties()
        await board.close()

        table = self.query_one(DataTable)
        table.clear()

        for b in bounties:
            status_color = {
                BountyStatus.OPEN: "red",
                BountyStatus.IN_PROGRESS: "yellow",
                BountyStatus.DONE: "green",
            }.get(b.status, "white")
            
            status_icon = {
                BountyStatus.OPEN: "🔴",
                BountyStatus.IN_PROGRESS: "🟡",
                BountyStatus.DONE: "✅",
            }.get(b.status, b.status.value)

            assignee = b.assigned_to.value if b.assigned_to else "None"
            
            table.add_row(
                f"#{b.id}",
                b.title,
                assignee,
                f"[{status_color}]{status_icon}[/]",
                str(b.priority),
                key=str(b.id)
            )
