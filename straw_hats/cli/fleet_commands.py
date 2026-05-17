"""Fleet CLI commands."""
import typer
from rich.console import Console
from rich.table import Table
from straw_hats.features.fleet import FleetManager

app = typer.Typer(name="fleet", help="Manage multiple ships (projects)")
console = Console()

@app.command("list")
def fleet_list() -> None:
    """Show all ships in the fleet."""
    fm = FleetManager()
    ships = fm.list_ships()
    if not ships:
        console.print("[dim]No ships in fleet. Create one with: ship fleet new <name>[/dim]")
        return
    table = Table(title="⚓ FLEET", border_style="green")
    table.add_column("Name", style="bold")
    table.add_column("Active", justify="center")
    for s in ships:
        table.add_row(s.name, "●" if s.active else "○")
    console.print(table)

@app.command("new")
def fleet_new(name: str) -> None:
    """Create a new ship."""
    fm = FleetManager()
    fm.create_ship(name)
    console.print(f"[green]⚓ Ship '{name}' created[/green]")

@app.command("switch")
def fleet_switch(name: str) -> None:
    """Switch active ship."""
    fm = FleetManager()
    fm.switch_ship(name)
    console.print(f"[green]Switched to ship: {name}[/green]")
