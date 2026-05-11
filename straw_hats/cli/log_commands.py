import typer
from rich.console import Console
from rich.markdown import Markdown
from straw_hats.features.ships_log import ShipsLog

app = typer.Typer(help="View the Ship's Log.")
console = Console()

@app.callback(invoke_without_command=True)
def show_log(ctx: typer.Context) -> None:
    """Show the Ship's Log."""
    if ctx.invoked_subcommand is None:
        s_log = ShipsLog()
        if s_log.log_path.exists():
            console.print(Markdown(s_log.log_path.read_text(encoding="utf-8")))
        else:
            console.print("Ship's Log is empty.")
