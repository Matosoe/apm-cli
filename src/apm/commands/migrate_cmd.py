"""apm migrate — convert existing aws-athena-mcp skills/tasks to APM packages.

Usage::

    apm migrate c:\\Projetos\\aws-athena-mcp --output ./apm-athena-package

What it does:
  1. Reads task YAML files from ``src/scheduler/tasks/`` in the source repo.
  2. Reads skill markdown files from ``state/skills/`` (local) or prompts
     to point at a local skill export directory.
  3. Wraps everything into a valid APM package directory with package.yaml.
  4. Adds YAML frontmatter to skill files that are missing it.
"""
from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

import typer
import yaml
from rich.console import Console

console = Console()

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slugify(text: str) -> str:
    return _SLUG_RE.sub("-", text.lower()).strip("-") or "skill"


def _extract_heading(content: str) -> str:
    for line in content.splitlines():
        if line.strip().startswith("# "):
            return line.strip().lstrip("# ").strip()
    return ""


def _extract_summary(content: str, max_chars: int = 300) -> str:
    current: list[str] = []
    paragraphs: list[str] = []
    for line in content.splitlines():
        if line.strip().startswith("#"):
            if current:
                paragraphs.append(" ".join(current).strip())
                current = []
            continue
        if line.strip():
            current.append(line.strip())
        elif current:
            paragraphs.append(" ".join(current).strip())
            current = []
    if current:
        paragraphs.append(" ".join(current).strip())
    text = " ".join(paragraphs[:2]) if paragraphs else content
    return text[:max_chars].strip()


def _has_frontmatter(content: str) -> bool:
    lines = content.splitlines()
    return bool(lines) and lines[0].strip() == "---"


def _add_frontmatter(
    content: str,
    skill_id: str,
    pkg_name: str,
    pkg_version: str,
    database_name: str | None = None,
    table_name: str | None = None,
    tags: list[str] | None = None,
) -> str:
    title = _extract_heading(content) or skill_id
    summary = _extract_summary(content)
    fm = {
        "skill_id": skill_id,
        "title": title,
        "summary": summary or title,
        "description": "",
        "database_name": database_name,
        "table_name": table_name,
        "tags": tags or [],
        "apm_package": pkg_name,
        "apm_version": pkg_version,
        "last_updated_at": datetime.now(UTC).isoformat(),
    }
    fm_yaml = yaml.dump(fm, allow_unicode=True, sort_keys=False).strip()
    return f"---\n{fm_yaml}\n---\n\n{content.lstrip()}"


def _migrate_task(src: Path, pkg_version: str) -> dict:
    """Load a legacy task YAML and ensure it has a version field."""
    data = yaml.safe_load(src.read_text(encoding="utf-8")) or {}
    if "version" not in data:
        data["version"] = pkg_version
    return data


def migrate(
    source_dir: Path = typer.Argument(
        ..., help="Path to the aws-athena-mcp repository root"
    ),
    output_dir: Path = typer.Option(
        Path("apm-athena-package"),
        "--output", "-o",
        help="Output APM package directory",
    ),
    pkg_name: str = typer.Option(
        "aws-athena-mcp",
        "--name", "-n",
        help="Package name for the generated package",
    ),
    pkg_version: str = typer.Option(
        "1.0.0",
        "--version", "-v",
        help="Package version",
    ),
    skills_dir: Path = typer.Option(
        None,
        "--skills-dir",
        help=(
            "Path to a directory with exported skill .md files. "
            "Defaults to <source_dir>/state/skills"
        ),
    ),
) -> None:
    """Migrate an aws-athena-mcp project to an APM package."""
    if not source_dir.is_dir():
        console.print(f"[red]Source directory not found:[/red] {source_dir}")
        raise typer.Exit(1)

    output_dir.mkdir(parents=True, exist_ok=True)
    out_skills = output_dir / "skills"
    out_tasks = output_dir / "tasks"
    out_skills.mkdir(exist_ok=True)
    out_tasks.mkdir(exist_ok=True)

    skill_src = skills_dir or (source_dir / "state" / "skills")
    task_src = source_dir / "src" / "scheduler" / "tasks"

    # ── Migrate tasks ─────────────────────────────────────────────────────────
    task_refs: list[str] = []
    if task_src.is_dir():
        for yaml_file in sorted(task_src.glob("*.yaml")):
            try:
                task_data = _migrate_task(yaml_file, pkg_version)
                out_path = out_tasks / yaml_file.name
                out_path.write_text(
                    yaml.dump(task_data, allow_unicode=True, sort_keys=False),
                    encoding="utf-8",
                )
                task_refs.append(f"tasks/{yaml_file.name}")
                console.print(f"  [dim]task →[/dim] tasks/{yaml_file.name}")
            except Exception as exc:
                console.print(f"  [yellow]Skip task {yaml_file.name}:[/yellow] {exc}")
    else:
        console.print(
            f"[yellow]Task dir not found: {task_src}[/yellow] "
            "(no tasks migrated)"
        )

    # ── Migrate skills ────────────────────────────────────────────────────────
    skill_refs: list[str] = []
    databases: set[str] = set()

    if skill_src.is_dir():
        for md_file in sorted(skill_src.rglob("*.md")):
            rel = md_file.relative_to(skill_src)
            parts = rel.parts

            # Detect db/table from path: skills/tables/{db}/{table}.md
            db_name: str | None = None
            tbl_name: str | None = None
            if len(parts) >= 2:
                db_name = parts[-2]
                tbl_name = md_file.stem
                skill_id = f"{db_name}.{tbl_name}"
                if db_name:
                    databases.add(db_name)
            else:
                skill_id = _slugify(md_file.stem)

            content = md_file.read_text(encoding="utf-8")
            if not _has_frontmatter(content):
                content = _add_frontmatter(
                    content,
                    skill_id=skill_id,
                    pkg_name=pkg_name,
                    pkg_version=pkg_version,
                    database_name=db_name,
                    table_name=tbl_name,
                )

            # Flatten to skills/{db}__{table}.md to avoid nested dirs
            if db_name and tbl_name:
                out_name = f"{db_name}__{tbl_name}.md"
            else:
                out_name = md_file.name
            out_path = out_skills / out_name
            out_path.write_text(content, encoding="utf-8")
            skill_refs.append(f"skills/{out_name}")
            console.print(f"  [dim]skill →[/dim] skills/{out_name}")
    else:
        console.print(
            f"[yellow]Skills dir not found: {skill_src}[/yellow] "
            "(no skills migrated)\n"
            "Re-run with [bold]--skills-dir[/bold] pointing at your skill export."
        )

    # ── Write package.yaml ────────────────────────────────────────────────────
    manifest = {
        "name": pkg_name,
        "version": pkg_version,
        "description": f"Migrated APM package from {source_dir.name}",
        "author": "",
        "tags": ["athena", "aws"],
        "min_apm_version": "0.1.0",
        "dependencies": [],
        "skills": skill_refs,
        "tasks": task_refs,
        "aws_context": {
            "region": None,
            "databases": sorted(databases),
        },
    }
    (output_dir / "package.yaml").write_text(
        yaml.dump(manifest, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    console.print(
        f"\n[green]✓[/green] Migration complete → [bold]{output_dir}[/bold]\n"
        f"  {len(skill_refs)} skills, {len(task_refs)} tasks\n\n"
        "Next: run [bold]apm validate[/bold] and [bold]apm publish[/bold]"
    )
