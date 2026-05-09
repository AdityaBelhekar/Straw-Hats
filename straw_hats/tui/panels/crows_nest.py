"""Crow's Nest panel for the War Room."""
from __future__ import annotations
from datetime import datetime

from textual.app import ComposeResult
from textual.widgets import RichLog
from textual.containers import Vertical


class CrowsNestPanel(Vertical):
    """Live scrolling feed of all crew activity."""

    def compose(self) -> ComposeResult:
        yield RichLog(id="crows-nest-log", wrap=True, highlight=True, markup=True)

    def on_mount(self) -> None:
        self.log_event("🔭 CROW'S NEST — LIVE FEED", style="bold yellow")
        self.log_event("Waiting for crew activity...", style="dim")

    def log_event(self, message: str, agent: str | None = None, style: str = "") -> None:
        """Log a new event with timestamp."""
        log_widget = self.query_one("#crows-nest-log", RichLog)
        
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = f"[{timestamp}] "
        if agent:
            prefix += f"[[bold cyan]{agent}[/bold cyan]] "
            
        formatted_message = f"{prefix}{message}"
        if style:
            formatted_message = f"[{style}]{formatted_message}[/{style}]"
            
        log_widget.write(formatted_message)
