import typer
from pathlib import Path
from rich.console import Console
from rich.markdown import Markdown
from straw_hats.memory.constitution import TeamConstitution

app = typer.Typer(help="Manage the Team Constitution.")
console = Console()

@app.callback(invoke_without_command=True)
def show_constitution(ctx: typer.Context) -> None:
    """Show the Team Constitution."""
    if ctx.invoked_subcommand is None:
        constitution = TeamConstitution(project_root=Path.cwd())
        console.print(Markdown(constitution.read()))
