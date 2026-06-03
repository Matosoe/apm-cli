"""apm publish command."""
from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

console = Console()


def publish(
    package_dir: Path = typer.Argument(
        ..., help="Path to package directory (must contain package.yaml)"
    ),
    token: str = typer.Option(
        None, "--token", "-t",
        envvar="APM_GITHUB_TOKEN",
        help="GitHub personal access token",
    ),
) -> None:
    """Publish a package to the GitHub APM registry."""
    from apm.commands.validate_cmd import _validate_dir
    from apm.registry.github import publish_package

    if not package_dir.is_dir():
        console.print(f"[red]Directory not found:[/red] {package_dir}")
        raise typer.Exit(1)

    # Validate first
    console.print("[dim]Validating package…[/dim]")
    errors = _validate_dir(package_dir)
    if errors:
        console.print("[red]Validation failed:[/red]")
        for e in errors:
            console.print(f"  [red]•[/red] {e}")
        raise typer.Exit(1)
    console.print("[green]✓[/green] Validation passed")

    console.print("[dim]Publishing to GitHub registry…[/dim]")
    try:
        publish_package(package_dir, token=token or None)
    except Exception as exc:
        console.print(f"[red]Publish failed:[/red] {exc}")
        raise typer.Exit(1) from exc

    console.print("[green]✓[/green] Package published successfully!")
