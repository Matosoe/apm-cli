"""Skill and task loader — parses installed APM files into model objects."""
from __future__ import annotations

from pathlib import Path

import yaml

from apm.models import Skill, SkillFrontmatter, TaskManifest


def _strip_frontmatter(text: str) -> tuple[dict, str]:
    """Split a markdown file into (frontmatter_dict, body_text)."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = next(
        (i for i, l in enumerate(lines[1:], 1) if l.strip() == "---"),
        None,
    )
    if end is None:
        return {}, text
    fm_text = "".join(lines[1:end])
    body = "".join(lines[end + 1:])
    return yaml.safe_load(fm_text) or {}, body


def load_skill(path: Path) -> Skill:
    """Load a skill from a .md file with YAML frontmatter."""
    content = path.read_text(encoding="utf-8")
    fm_data, _ = _strip_frontmatter(content)
    fm = SkillFrontmatter.model_validate(fm_data)
    return Skill(frontmatter=fm, content_markdown=content)


def load_task(path: Path) -> TaskManifest:
    """Load a task from a .yaml file."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return TaskManifest.model_validate(data)


def load_all_skills(skill_paths: list[Path]) -> list[Skill]:
    skills: list[Skill] = []
    for p in skill_paths:
        try:
            skills.append(load_skill(p))
        except (ValueError, KeyError, yaml.YAMLError):
            pass  # skip malformed files


def load_all_tasks(task_paths: list[Path]) -> list[TaskManifest]:
    tasks: list[TaskManifest] = []
    for p in task_paths:
        try:
            tasks.append(load_task(p))
        except (ValueError, KeyError, yaml.YAMLError):
            pass
    return tasks


def search_skills(
    skills: list[Skill],
    query: str,
    limit: int = 10,
) -> list[Skill]:
    """Simple full-text search over loaded skills."""
    q = query.lower()
    words = q.split()

    def score(s: Skill) -> int:
        fm = s.frontmatter
        text = " ".join(
            [
                fm.skill_id,
                fm.title,
                fm.summary,
                fm.description,
                fm.database_name or "",
                fm.table_name or "",
                " ".join(fm.tags),
            ]
        ).lower()
        return sum(1 for w in words if w in text)

    ranked = sorted(skills, key=score, reverse=True)
    return [s for s in ranked if score(s) > 0][:limit]
