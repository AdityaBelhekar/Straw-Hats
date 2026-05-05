"""CLI commands for memory management."""
import asyncio
import typer
from rich.console import Console

app = typer.Typer(name="memory", help="View and manage crew memory")
console = Console()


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
