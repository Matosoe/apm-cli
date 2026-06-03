"""apm uninstall command."""
from __future__ import annotations

import shutil

import typer
from rich.console import Console

console = Console()


def uninstall(
    package: str = typer.Argument(..., help="Package name to remove"),
    keep_files: bool = typer.Option(
        False, "--keep-files", help="Keep downloaded files, only remove from index"
    ),
) -> None:
    """Uninstall an APM package."""
    from apm.registry.local import get_installed, unregister_package

    pkg = get_installed(package)
    if pkg is None:
        console.print(f"[yellow]Package '{package}' is not installed.[/yellow]")
        raise typer.Exit(0)

    if not keep_files and pkg.install_path.exists():
        shutil.rmtree(pkg.install_path)
        console.print(f"[dim]Removed files at {pkg.install_path}[/dim]")

    unregister_package(package)
    console.print(f"[green]✓[/green] Uninstalled [bold]{package}[/bold]")
