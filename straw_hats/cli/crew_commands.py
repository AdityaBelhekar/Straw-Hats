"""CLI commands for crew management."""
from __future__ import annotations
import typer
from rich.console import Console
from rich.table import Table
from straw_hats.core.agent import AgentRole, AGENT_EMOJIS

app = typer.Typer(name="crew", help="Manage your crew")
console = Console(force_terminal=True)


@app.callback(invoke_without_command=True)
def crew_list(ctx: typer.Context) -> None:
    """Show all crew members."""
    if ctx.invoked_subcommand is not None:
        return
    table = Table(title="THE CREW", border_style="green")
    table.add_column("Role", style="bold")
    table.add_column("Model", style="cyan")
    table.add_column("Status", justify="center")
    table.add_column("Trust", justify="center")

    for role in AgentRole:
        emoji = AGENT_EMOJIS.get(role, "")
        table.add_row(f"{emoji} {role.value}", "not assigned", "o", "-")

    console.print(table)

