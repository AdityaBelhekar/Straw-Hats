import asyncio
import typer
from rich.console import Console
from rich.table import Table
from straw_hats.features.bounty_board import BountyBoard, BountyStatus, Bounty
from straw_hats.core.agent import AgentRole

app = typer.Typer(help="Manage the Ship's Bounty Board.")
console = Console()

async def get_board() -> BountyBoard:
    board = BountyBoard()
    await board.initialize()
    return board

@app.command(name="list")
def list_bounties(status: BountyStatus = typer.Option(None, help="Filter by status")) -> None:
    """List all bounties on the board."""
    async def _run():
        board = await get_board()
        bounties = await board.list_bounties(status=status)
        await board.close()

        if not bounties:
            console.print("[dim]No bounties found.[/dim]")
            return

        table = Table(title="☠️ BOUNTY BOARD")
        table.add_column("ID", justify="right", style="cyan", no_wrap=True)
        table.add_column("Mission", style="magenta")
        table.add_column("Assignee", style="green")
        table.add_column("Status", style="yellow")
        table.add_column("Priority", justify="right")

        for b in bounties:
            status_color = {
                BountyStatus.OPEN: "red",
                BountyStatus.IN_PROGRESS: "yellow",
                BountyStatus.DONE: "green",
            }.get(b.status, "white")
            
            status_icon = {
                BountyStatus.OPEN: "🔴 Open",
                BountyStatus.IN_PROGRESS: "🟡 Doing",
                BountyStatus.DONE: "✅ Done",
            }.get(b.status, b.status.value)

            assignee = b.assigned_to.value if b.assigned_to else "Unassigned"
            table.add_row(
                f"#{b.id}",
                b.title,
                assignee,
                f"[{status_color}]{status_icon}[/{status_color}]",
                str(b.priority)
            )

        console.print(table)

    asyncio.run(_run())


@app.command()
def add(
    title: str = typer.Argument(..., help="Title of the bounty"),
    description: str = typer.Option("", help="Detailed description"),
    assignee: str = typer.Option(None, help="Role to assign (e.g. Bosun)"),
    priority: int = typer.Option(3, help="Priority 1 (high) to 5 (low)")
) -> None:
    """Post a new bounty to the board."""
    async def _run():
        board = await get_board()
        role = None
        if assignee:
            try:
                role = AgentRole(assignee)
            except ValueError:
                console.print(f"[red]Invalid role:[/red] {assignee}")
                await board.close()
                raise typer.Exit(1)
        
        b = Bounty(title=title, description=description, assigned_to=role, priority=priority)
        b = await board.add(b)
        await board.close()
        console.print(f"[green]Added Bounty #{b.id}:[/green] {b.title}")

    asyncio.run(_run())


@app.command()
def assign(
    bounty_id: int = typer.Argument(..., help="ID of the bounty"),
    agent: str = typer.Argument(..., help="Agent role (e.g. Bosun)")
) -> None:
    """Assign a bounty to a crew member."""
    async def _run():
        board = await get_board()
        try:
            role = AgentRole(agent)
        except ValueError:
            console.print(f"[red]Invalid role:[/red] {agent}")
            await board.close()
            raise typer.Exit(1)

        b = await board.assign(bounty_id, role)
        await board.close()
        if b:
            console.print(f"[green]Assigned Bounty #{b.id} to {role.value}[/green]")
        else:
            console.print(f"[red]Bounty #{bounty_id} not found.[/red]")

    asyncio.run(_run())


@app.command()
def done(bounty_id: int = typer.Argument(..., help="ID of the bounty")) -> None:
    """Mark a bounty as complete."""
    async def _run():
        board = await get_board()
        b = await board.complete(bounty_id)
        await board.close()
        if b:
            console.print(f"[green]Bounty #{b.id} marked as DONE! ✅[/green]")
        else:
            console.print(f"[red]Bounty #{bounty_id} not found.[/red]")

    asyncio.run(_run())


@app.command()
def show(bounty_id: int = typer.Argument(..., help="ID of the bounty")) -> None:
    """Show details for a specific bounty."""
    async def _run():
        board = await get_board()
        b = await board.get(bounty_id)
        await board.close()
        
        if not b:
            console.print(f"[red]Bounty #{bounty_id} not found.[/red]")
            return

        console.print(f"\n[bold cyan]☠️ BOUNTY #{b.id}[/bold cyan] - {b.title}")
        console.print(f"Status: {b.status.value}")
        console.print(f"Assignee: {b.assigned_to.value if b.assigned_to else 'None'}")
        console.print(f"Priority: {b.priority}")
        console.print(f"Description:\n{b.description}\n")

    asyncio.run(_run())
