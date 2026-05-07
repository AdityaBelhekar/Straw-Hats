"""Skills CLI commands — ship skills list/search/show."""
from __future__ import annotations

from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich import box

from straw_hats.skills.registry import SkillRegistry

app = typer.Typer(help="📜 Manage skill scrolls — the crew's reusable knowledge base.")
console = Console()


def _make_registry() -> SkillRegistry:
    """Instantiate and load the global skill registry."""
    registry = SkillRegistry()
    registry.load_all()
    return registry


def _source_style(source: str) -> str:
    """Return a Rich-styled source badge."""
    styles = {
        "builtin": "[bold cyan]builtin[/bold cyan]",
        "user": "[bold green]user[/bold green]",
        "workspace": "[bold yellow]workspace[/bold yellow]",
        "auto_created": "[bold magenta]auto_created[/bold magenta]",
    }
    return styles.get(source, source)


@app.command("list")
def list_skills(
    role: Annotated[
        Optional[str],
        typer.Option("--role", "-r", help="Filter by agent role (e.g. bosun, engineer)."),
    ] = None,
) -> None:
    """List all available skill scrolls, optionally filtered by agent role."""
    registry = _make_registry()

    if role:
        # Normalize: "bosun" → "Bosun"
        normalized = role.strip().title()
        skills = registry.get_for_agent(normalized)
        title = f"📜 Skill Scrolls — Role: [bold]{normalized}[/bold]"
    else:
        skills = registry.list_all()
        title = "📜 Skill Scrolls — All"

    if not skills:
        console.print(f"[yellow]No skills found{' for role: ' + role if role else ''}.[/yellow]")
        raise typer.Exit()

    table = Table(
        title=title,
        box=box.ROUNDED,
        show_lines=False,
        header_style="bold yellow",
        border_style="dim",
    )
    table.add_column("Name", style="bold white", no_wrap=True)
    table.add_column("Version", style="dim", justify="center")
    table.add_column("Roles", style="cyan")
    table.add_column("Tags", style="green")
    table.add_column("Source", justify="center")
    table.add_column("Description")

    for skill in skills:
        fm = skill.frontmatter
        roles_str = ", ".join(fm.roles) if fm.roles else "[dim]all[/dim]"
        tags_str = ", ".join(fm.tags[:4])  # show max 4 tags
        if len(fm.tags) > 4:
            tags_str += f" [dim]+{len(fm.tags) - 4}[/dim]"

        table.add_row(
            fm.name,
            fm.version,
            roles_str,
            tags_str,
            _source_style(skill.source),
            fm.description[:60] + ("…" if len(fm.description) > 60 else ""),
        )

    console.print(table)
    console.print(f"[dim]Total: {len(skills)} skill(s)[/dim]")


@app.command("search")
def search_skills(
    query: Annotated[str, typer.Argument(help="Search term — matches name, description, and tags.")],
) -> None:
    """Search skill scrolls by name, description, or tag."""
    registry = _make_registry()
    results = registry.search(query)

    if not results:
        console.print(f"[yellow]No skills matched '[bold]{query}[/bold]'.[/yellow]")
        raise typer.Exit()

    table = Table(
        title=f"🔍 Skills matching '[bold]{query}[/bold]'",
        box=box.ROUNDED,
        header_style="bold yellow",
        border_style="dim",
    )
    table.add_column("Name", style="bold white", no_wrap=True)
    table.add_column("Roles", style="cyan")
    table.add_column("Tags", style="green")
    table.add_column("Source", justify="center")
    table.add_column("Description")

    for skill in results:
        fm = skill.frontmatter
        roles_str = ", ".join(fm.roles) if fm.roles else "[dim]all[/dim]"
        tags_str = ", ".join(fm.tags)

        table.add_row(
            fm.name,
            roles_str,
            tags_str,
            _source_style(skill.source),
            fm.description[:70] + ("…" if len(fm.description) > 70 else ""),
        )

    console.print(table)
    console.print(f"[dim]{len(results)} result(s) for '{query}'[/dim]")


@app.command("show")
def show_skill(
    name: Annotated[str, typer.Argument(help="Exact skill name to display.")],
) -> None:
    """Show the full content of a skill scroll."""
    registry = _make_registry()
    skill = registry.get(name)

    if not skill:
        console.print(f"[red]Skill '[bold]{name}[/bold]' not found.[/red]")
        console.print("[dim]Run 'ship skills list' to see available skills.[/dim]")
        raise typer.Exit(code=1)

    fm = skill.frontmatter
    roles_str = ", ".join(fm.roles) if fm.roles else "all agents"
    tags_str = ", ".join(fm.tags) if fm.tags else "—"

    # Header panel with metadata
    meta = (
        f"[bold]Version:[/bold] {fm.version}  "
        f"[bold]Source:[/bold] {_source_style(skill.source)}\n"
        f"[bold]Roles:[/bold] [cyan]{roles_str}[/cyan]  "
        f"[bold]Tags:[/bold] [green]{tags_str}[/green]\n"
        f"[bold]Path:[/bold] [dim]{skill.path}[/dim]"
    )
    console.print(
        Panel(
            meta,
            title=f"📜 [bold yellow]{fm.name}[/bold yellow] — {fm.description}",
            border_style="yellow",
            padding=(1, 2),
        )
    )

    # Skill body rendered as Markdown
    console.print(Panel(Markdown(skill.body), border_style="dim", padding=(1, 2)))
