"""apm validate command."""
from __future__ import annotations

from pathlib import Path

import typer
import yaml
from rich.console import Console

from apm.models import PackageManifest, SkillFrontmatter, TaskManifest

console = Console()


def _validate_dir(package_dir: Path) -> list[str]:
    """Return a list of validation error strings (empty = OK)."""
    errors: list[str] = []

    # 1. package.yaml must exist and be valid
    manifest_path = package_dir / "package.yaml"
    if not manifest_path.exists():
        errors.append("package.yaml not found")
        return errors

    try:
        data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        manifest = PackageManifest.model_validate(data)
    except Exception as exc:
        errors.append(f"package.yaml invalid: {exc}")
        return errors

    # 2. Every declared skill file must exist and have valid frontmatter
    for skill_rel in manifest.skills:
        skill_path = package_dir / skill_rel
        if not skill_path.exists():
            errors.append(f"Skill file not found: {skill_rel}")
            continue
        content = skill_path.read_text(encoding="utf-8")
        lines = content.splitlines(keepends=True)
        if not lines or lines[0].strip() != "---":
            errors.append(f"{skill_rel}: missing YAML frontmatter (expected --- header)")
            continue
        end = next(
            (i for i, l in enumerate(lines[1:], 1) if l.strip() == "---"),
            None,
        )
        if end is None:
            errors.append(f"{skill_rel}: frontmatter not closed with ---")
            continue
        fm_text = "".join(lines[1:end])
        try:
            fm_data = yaml.safe_load(fm_text) or {}
            SkillFrontmatter.model_validate(fm_data)
        except Exception as exc:
            errors.append(f"{skill_rel}: frontmatter error — {exc}")

    # 3. Every declared task file must exist and be valid YAML
    for task_rel in manifest.tasks:
        task_path = package_dir / task_rel
        if not task_path.exists():
            errors.append(f"Task file not found: {task_rel}")
            continue
        try:
            task_data = yaml.safe_load(task_path.read_text(encoding="utf-8"))
            TaskManifest.model_validate(task_data)
        except Exception as exc:
            errors.append(f"{task_rel}: invalid — {exc}")

    return errors


def validate(
    package_dir: Path = typer.Argument(
        ..., help="Path to package directory"
    ),
) -> None:
    """Validate an APM package structure and schema before publishing."""
    if not package_dir.is_dir():
        console.print(f"[red]Directory not found:[/red] {package_dir}")
        raise typer.Exit(1)

    errors = _validate_dir(package_dir)
    if errors:
        console.print(f"[red]✗ {len(errors)} validation error(s):[/red]")
        for e in errors:
            console.print(f"  [red]•[/red] {e}")
        raise typer.Exit(1)
    else:
        console.print("[green]✓ Package is valid![/green]")
