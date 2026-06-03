"""apm list command."""
from __future__ import annotations

from rich.console import Console
from rich.table import Table

console = Console()


def list_packages() -> None:
    """List all installed APM packages."""
    from apm.registry.local import load_installed

    packages = load_installed()
    if not packages:
        console.print("[yellow]No packages installed.[/yellow]")
        console.print("Run [bold]apm search[/bold] to find packages.")
        return

    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("Name")
    table.add_column("Version")
    table.add_column("Skills")
    table.add_column("Tasks")
    table.add_column("Installed")
    for p in packages:
        table.add_row(
            p.name,
            p.version,
            str(len(p.skills)),
            str(len(p.tasks)),
            p.installed_at.strftime("%Y-%m-%d"),
        )
    console.print(table)
