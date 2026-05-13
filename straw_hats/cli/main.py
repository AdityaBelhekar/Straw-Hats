import asyncio
import typer
from rich.console import Console
from straw_hats.cli.crew_commands import app as crew_app
from straw_hats.cli.memory_commands import app as memory_app
from straw_hats.cli.skills_commands import app as skills_app
from straw_hats.cli.bounty_commands import app as bounty_app
from straw_hats.cli.log_commands import app as log_app
from straw_hats.cli.constitution_commands import app as constitution_app
from straw_hats.cli.model_commands import app as model_app
from straw_hats.cli.bounty_commands import list_bounties

app = typer.Typer(help="Straw-Hats: Your terminal-native multi-agent dev team.")
app.add_typer(crew_app, name="crew")
app.add_typer(memory_app, name="memory")
app.add_typer(skills_app, name="skills")
app.add_typer(bounty_app, name="bounty")
app.add_typer(log_app, name="log")
app.add_typer(constitution_app, name="constitution")
app.add_typer(model_app, name="models")

# Add a top-level bounties command for convenience
app.command(name="bounties")(list_bounties)
console = Console()

BANNER = """
[bold yellow]
     ☠️ STRAW-HATS ☠️
   The Ship is Setting Sail!
[/bold yellow]
"""


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand is None:
        from straw_hats.tui.war_room import WarRoom
        WarRoom().run()


@app.command()
def init() -> None:
    """Initialize a new Straw-Hats crew."""
    console.print("[green]Initializing crew...[/green] Not yet implemented.")


@app.command()
def start() -> None:
    """Start the Straw-Hats gateway daemon."""
    console.print("[green]Starting gateway...[/green] Not yet implemented.")


@app.command()
def stop() -> None:
    """Stop the Straw-Hats gateway daemon."""
    console.print("[red]Stopping gateway...[/red] Not yet implemented.")


@app.command()
def status() -> None:
    """Check the status of the Straw-Hats gateway."""
    console.print("Gateway not running (Not yet implemented).")


@app.command()
def version() -> None:
    """Print the version."""
    console.print("Straw-Hats Version 0.1.0")


@app.command()
def theme(name: str = typer.Argument(..., help="Theme name (dark, hacker, nautical)")) -> None:
    """Set the War Room theme."""
    from straw_hats.tui.themes import THEMES
    if name not in THEMES:
        console.print(f"[red]Error:[/red] Theme '{name}' not found. Available: {', '.join(THEMES.keys())}")
        raise typer.Exit(1)
    
    # In the future this should save to a config file
    console.print(f"[green]Theme set to '{name}'.[/green] (Persistence not yet implemented)")


@app.command()
def chat(message: str = typer.Argument(..., help="Message to send to the Captain")) -> None:
    """Send a single message to the Captain and get a response."""
    from straw_hats.core.gateway import Gateway

    async def _run() -> None:
        gw = Gateway()
        await gw.start()
        try:
            response = await gw.handle_message(message)
            console.print(f"\n[bold green]🎖 Captain:[/bold green] {response}\n")
        finally:
            await gw.stop()
    asyncio.run(_run())


@app.command()
def run() -> None:
    """Start the interactive CLI channel — the Ship's War Room (text mode)."""
    from straw_hats.core.gateway import Gateway
    from straw_hats.channels.cli import CLIChannel

    async def _run() -> None:
        gw = Gateway()
        await gw.start()

        channel = CLIChannel()
        gw.register_channel(channel)
        channel.set_handler(gw.handle_incoming)

        try:
            await channel.start()   # blocking prompt loop
        finally:
            await gw.stop()

    console.print(BANNER)
    asyncio.run(_run())


if __name__ == "__main__":
    app()
