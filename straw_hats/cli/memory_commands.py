"""CLI commands for memory management."""
import asyncio
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from straw_hats.core.agent import AgentRole
from straw_hats.memory.agent_memory import AgentMemory
from straw_hats.memory.team_memory import TeamMemory

app = typer.Typer(name="memory", help="View and manage crew memory")
console = Console()


@app.callback(invoke_without_command=True)
def memory_overview(ctx: typer.Context) -> None:
    """Show memory overview for all agents + team."""
    if ctx.invoked_subcommand is not None:
        return
    table = Table(title="🧠 Memory Overview", border_style="green")
    table.add_column("Agent", style="bold")
    table.add_column("MEMORY.md", justify="right")
    table.add_column("USER.md", justify="right")

    # Team memory
    tm = TeamMemory()
    used, limit = tm.usage("memory")
    table.add_row("🏴 Team", f"{used}/{limit}", "—")

    for role in AgentRole:
        mem = AgentMemory(role=role.value)
        m_used, m_limit = mem.usage("memory")
        u_used, u_limit = mem.usage("user")
        table.add_row(role.value, f"{m_used}/{m_limit}", f"{u_used}/{u_limit}")
    console.print(table)


@app.command()
def agent(role: str = typer.Argument(..., help="Agent role name")) -> None:
    """Show a specific agent's memory."""
    mem = AgentMemory(role=role)
    console.print(Panel(mem.render_for_prompt() or "[dim]Empty[/dim]", title=f"Memory: {role}"))


@app.command()
def team() -> None:
    """Show team memory."""
    tm = TeamMemory()
    console.print(Panel(tm.read("memory") or "[dim]Empty[/dim]", title="Team Memory"))


@app.command()
def search(query: str = typer.Argument(..., help="Search query")) -> None:
    """Search past sessions for a keyword or phrase."""
    from straw_hats.core.session import SessionStore

    async def _search():
        store = SessionStore()
        await store.initialize()
        results = await store.search_sessions(query)
        if not results:
            console.print("[dim]No results found.[/dim]")
        for r in results:
            console.print(f"[cyan]{r['timestamp']}[/cyan] [{r['agent_role']}] {r['excerpt']}")
        await store.close()

    asyncio.run(_search())


@app.command()
def clear(target: str, role: str = "team", confirm: bool = typer.Option(False, "--confirm")) -> None:
    """Clear memory. Requires --confirm flag."""
    if not confirm:
        console.print("[red]This is destructive. Use --confirm to proceed.[/red]")
        return
    if role == "team":
        path = TeamMemory()._memory_path
    else:
        path = AgentMemory(role=role)._get_path("memory" if target == "memory" else "user")
    path.write_text("", encoding="utf-8")
    console.print(f"[green]Cleared {target} for {role}[/green]")
