"""apm init — scaffold a new APM package directory."""
from __future__ import annotations

from pathlib import Path

import typer
import yaml
from rich.console import Console

console = Console()


def init(
    output_dir: Path = typer.Argument(
        Path("."), help="Directory to scaffold (default: current dir)"
    ),
    name: str = typer.Option(None, "--name", "-n", help="Package name"),
    author: str = typer.Option("", "--author", "-a", help="Author name"),
) -> None:
    """Scaffold a new APM package with example skill and task files."""
    output_dir.mkdir(parents=True, exist_ok=True)

    pkg_name = name or output_dir.resolve().name
    pkg_name = pkg_name.lower().replace(" ", "-")

    # package.yaml
    manifest = {
        "name": pkg_name,
        "version": "0.1.0",
        "description": f"APM package — {pkg_name}",
        "author": author,
        "tags": [],
        "min_apm_version": "0.1.0",
        "dependencies": [],
        "skills": ["skills/example_skill.md"],
        "tasks": ["tasks/example_task.yaml"],
        "aws_context": {"region": None, "databases": []},
    }
    (output_dir / "package.yaml").write_text(
        yaml.dump(manifest, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    # Example skill
    skill_dir = output_dir / "skills"
    skill_dir.mkdir(exist_ok=True)
    (skill_dir / "example_skill.md").write_text(
        """\
---
skill_id: example.skill
title: "Example Skill"
summary: "A brief description of what this skill does."
description: "Extended description for the agent context window."
database_name: null
table_name: null
tags: [example]
---

# Example Skill

Describe the business context, column definitions, and example queries here.

## Common Queries

```sql
SELECT *
FROM example_table
LIMIT 10;
```
""",
        encoding="utf-8",
    )

    # Example task
    task_dir = output_dir / "tasks"
    task_dir.mkdir(exist_ok=True)
    (task_dir / "example_task.yaml").write_text(
        """\
id: example_task
name: "Example Task"
version: "0.1.0"
description: "An example automated task workflow."
tags: [example]
stop_on_failure: false
steps:
  - tool: some_mcp_tool
    arguments:
      param: "value"
    description: "Step description"
""",
        encoding="utf-8",
    )

    console.print(f"[green]✓[/green] Scaffolded package [bold]{pkg_name}[/bold]")
    console.print(f"  {output_dir / 'package.yaml'}")
    console.print(f"  {output_dir / 'skills' / 'example_skill.md'}")
    console.print(f"  {output_dir / 'tasks' / 'example_task.yaml'}")
    console.print(
        "\nEdit [bold]package.yaml[/bold] then run "
        "[bold]apm validate .[/bold] before publishing."
    )
