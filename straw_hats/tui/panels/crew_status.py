"""Crew status panel for the War Room."""
from __future__ import annotations
from typing import Dict, Any

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import Static
from textual.reactive import reactive


class CrewMemberStatus(Static):
    """A single crew member's status."""
    
    agent_name = reactive("")
    status = reactive("idle")
    current_task = reactive("")

    def __init__(self, agent_name: str, status: str = "idle", current_task: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.agent_name = agent_name
        self.status = status
        self.current_task = current_task

    def render(self) -> str:
        # Status indicators
        indicators = {
            "active": "[green]● active[/green]",
            "idle": "[dim]○ idle[/dim]",
            "blocked": "[red]⚠ blocked[/red]",
            "shore_leave": "[blue]💤 shore leave[/blue]",
        }
        status_text = indicators.get(self.status, f"○ {self.status}")
        
        # Truncate task
        task_text = self.current_task
        if len(task_text) > 30:
            task_text = task_text[:27] + "..."
            
        return f"{self.agent_name} {status_text}\n  [dim]{task_text}[/dim]"


class CrewStatusPanel(Static):
    """Reactive widget showing all crew members."""

    def compose(self) -> ComposeResult:
        yield Static("👥 CREW STATUS", classes="panel-title")
        with VerticalScroll(id="crew-scroll"):
            yield CrewMemberStatus("🎖 Captain", "active", "Waiting for instructions")
            yield CrewMemberStatus("🗺️ Navigator", "idle", "")
            yield CrewMemberStatus("⚓ Bosun", "idle", "")
            yield CrewMemberStatus("⚙️ Engineer", "idle", "")
            yield CrewMemberStatus("🔧 Carpenter", "idle", "")
            yield CrewMemberStatus("🔬 Surgeon", "idle", "")
            yield CrewMemberStatus("🔐 Powder Monkey", "idle", "")
            yield CrewMemberStatus("📋 Quartermaster", "idle", "")

    # For future: we can add methods to update specific members based on events.
