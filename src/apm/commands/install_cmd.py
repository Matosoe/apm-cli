"""apm install / apm info commands."""
from __future__ import annotations

import typer
from rich.console import Console

console = Console()


def install(
    package: str = typer.Argument(
        ..., help="Package name, optionally with @version (e.g. aws-athena-orders@1.0.0)"
    ),
) -> None:
    """Install an APM package from the GitHub registry."""
    from apm.registry.github import download_package, fetch_registry_index
    from apm.registry.local import PACKAGES_DIR, register_package
    from apm.models import PackageManifest
    import yaml

    # Parse name@version
    if "@" in package:
        name, version = package.split("@", 1)
    else:
        name = package
        version = None

    # Resolve version from registry index if not specified
    if version is None:
        console.print("[dim]Resolving latest version from registry…[/dim]")
        try:
            entries = fetch_registry_index()
        except Exception as exc:
            console.print(f"[red]Could not fetch registry:[/red] {exc}")
            raise typer.Exit(1) from exc
        matching = [e for e in entries if e.name == name]
        if not matching:
            console.print(
                f"[red]Package '{name}' not found in registry.[/red]\n"
                "Run [bold]apm search[/bold] to browse available packages."
            )
            raise typer.Exit(1)
        # Pick highest version (simple string sort; semver sort not needed for MVP)
        version = sorted(e.version for e in matching)[-1]

    console.print(f"[bold]Installing[/bold] {name}@{version} …")
    try:
        pkg_dir = download_package(name, version, PACKAGES_DIR)
    except Exception as exc:
        console.print(f"[red]Download failed:[/red] {exc}")
        raise typer.Exit(1) from exc

    manifest_data = yaml.safe_load(
        (pkg_dir / "package.yaml").read_text(encoding="utf-8")
    )
    manifest = PackageManifest.model_validate(manifest_data)
    installed = register_package(manifest, pkg_dir)
    console.print(
        f"[green]✓[/green] Installed [bold]{name}@{version}[/bold] "
        f"({len(installed.skills)} skills, {len(installed.tasks)} tasks)"
    )


def info(
    package: str = typer.Argument(..., help="Package name"),
) -> None:
    """Show details for an installed package."""
    from apm.registry.local import get_installed

    pkg = get_installed(package)
    if pkg is None:
        console.print(
            f"[red]Package '{package}' is not installed.[/red] "
            "Run [bold]apm install[/bold] first."
        )
        raise typer.Exit(1)

    console.print(f"[bold]{pkg.name}[/bold] @ {pkg.version}")
    console.print(f"  Installed : {pkg.installed_at.strftime('%Y-%m-%d %H:%M')}")
    console.print(f"  Path      : {pkg.install_path}")
    console.print(f"  Skills    : {len(pkg.skills)}")
    for s in pkg.skills:
        console.print(f"    - {s}")
    console.print(f"  Tasks     : {len(pkg.tasks)}")
    for t in pkg.tasks:
        console.print(f"    - {t}")
