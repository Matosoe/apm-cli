"""apm search — search the GitHub registry."""
from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

console = Console()


def search(
    query: str = typer.Argument(..., help="Search query"),
    limit: int = typer.Option(10, "--limit", "-n", help="Max results"),
) -> None:
    """Search the APM registry for packages matching QUERY."""
    from apm.registry.github import search_registry

    console.print(f"[bold]Searching registry for:[/bold] {query}\n")
    try:
        results = search_registry(query, limit=limit)
    except Exception as exc:
        console.print(f"[red]Registry error:[/red] {exc}")
        raise typer.Exit(1) from exc

    if not results:
        console.print("[yellow]No packages found.[/yellow]")
        return

    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("Name")
    table.add_column("Version")
    table.add_column("Description")
    table.add_column("Tags")
    for r in results:
        table.add_row(
            r.name,
            r.version,
            r.description[:60] + ("…" if len(r.description) > 60 else ""),
            ", ".join(r.tags),
        )
    console.print(table)
