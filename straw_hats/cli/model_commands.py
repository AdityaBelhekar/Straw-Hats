import asyncio
import typer
from rich.console import Console
from rich.table import Table
from straw_hats.providers.registry import ProviderRegistry
from straw_hats.config.settings import Settings
from straw_hats.features.profiler import ModelProfiler

app = typer.Typer(help="Manage and profile models.")
console = Console()

@app.command(name="profile")
def profile_model(model: str = typer.Argument(..., help="Name of the model to profile")) -> None:
    """Run a 60-second benchmark on a model to build a capability profile."""
    
    settings = Settings()
    registry = ProviderRegistry()
    for pc in settings.providers:
        registry.register_provider(pc)

    if not registry.has_model(model):
        console.print(f"[red]Error:[/red] Model '{model}' not found in registered providers.")
        raise typer.Exit(1)
        
    provider = registry.get_provider(model)
    profiler = ModelProfiler()
    
    async def _run():
        with console.status(f"[bold green]Profiling {model}... This takes ~60 seconds[/bold green]"):
            profile = await profiler.profile_model(model, provider)
            
        table = Table(title=f"Model Profile: {model}")
        table.add_column("Metric", style="cyan")
        table.add_column("Score", style="magenta")
        
        table.add_row("Reasoning", f"{profile.reasoning:.2f}")
        table.add_row("Code Quality", f"{profile.code_quality:.2f}")
        table.add_row("Speed", f"{profile.speed:.2f}")
        table.add_row("Instruction Following", f"{profile.instruction_following:.2f}")
        table.add_row("Review Accuracy", f"{profile.review_accuracy:.2f}")
        table.add_row("Research Depth", f"{profile.research_depth:.2f}")
        table.add_row("Synthesis Quality", f"{profile.synthesis_quality:.2f}")
        table.add_row("Orchestration Score", f"{profile.orchestration_score:.2f}")
        table.add_row("Best Roles", ", ".join(profile.best_roles))
        if profile.best_for:
            table.add_row("Best For", ", ".join(profile.best_for))

        console.print(table)
        console.print(f"Profile cached to: {profiler.CACHE_PATH}")

    asyncio.run(_run())
