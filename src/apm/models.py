"""Agent Package Manager — models for package.yaml, skills and tasks."""
from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

_SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-([\da-zA-Z\-]+(?:\.[\da-zA-Z\-]+)*))?$"
)
_PACKAGE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9\-_]{0,63}$")


def _now_utc() -> datetime:
    return datetime.now(UTC)


# ─────────────────────────────────────────────────────────────────────────────
# Skill models
# ─────────────────────────────────────────────────────────────────────────────

class SkillFrontmatter(BaseModel):
    """YAML frontmatter block embedded at the top of every skill .md file.

    Example::

        ---
        skill_id: analytics.orders_daily
        title: "Daily orders analysis"
        summary: "Queries to analyse daily order volume and revenue."
        description: "Extended description for the agent context window."
        database_name: analytics
        table_name: orders
        tags: [orders, daily, revenue]
        apm_package: aws-athena-analytics
        apm_version: "1.0.0"
        ---
    """

    skill_id: str
    title: str
    summary: str
    description: str = ""
    database_name: str | None = None
    table_name: str | None = None
    tags: list[str] = Field(default_factory=list)
    apm_package: str | None = None
    apm_version: str | None = None
    last_updated_at: datetime = Field(default_factory=_now_utc)

    @field_validator("skill_id")
    @classmethod
    def _validate_skill_id(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("skill_id cannot be empty")
        # Allow alphanumeric, dots, hyphens, underscores
        if not re.match(r"^[a-zA-Z0-9][a-zA-Z0-9._\-]{0,127}$", v):
            raise ValueError(f"Invalid skill_id: {v!r}")
        return v


class Skill(BaseModel):
    """A skill loaded from a .md file (frontmatter + body content)."""

    frontmatter: SkillFrontmatter
    content_markdown: str  # full raw markdown including frontmatter

    @property
    def skill_id(self) -> str:
        return self.frontmatter.skill_id

    @property
    def body(self) -> str:
        """Markdown body without the frontmatter block."""
        lines = self.content_markdown.splitlines(keepends=True)
        if lines and lines[0].strip() == "---":
            end = next(
                (i for i, l in enumerate(lines[1:], 1)
                 if l.strip() == "---"),
                None
            )
            if end is not None:
                return "".join(lines[end + 1:]).lstrip("\n")
        return self.content_markdown


# ─────────────────────────────────────────────────────────────────────────────
# Task models
# ─────────────────────────────────────────────────────────────────────────────

class TaskStep(BaseModel):
    """A single step inside a task definition."""

    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    description: str = ""


class TaskManifest(BaseModel):
    """Schema for task .yaml files inside an APM package.

    Compatible with the existing scheduler task format used by
    ``src/scheduler/tasks/*.yaml`` in aws-athena-mcp.
    """

    id: str
    name: str
    version: str = "1.0.0"
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    stop_on_failure: bool = True
    steps: list[TaskStep] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _validate_id(cls, v: str) -> str:
        v = v.strip()
        if not re.match(r"^[a-z0-9][a-z0-9_\-]{0,63}$", v):
            raise ValueError(f"Invalid task id: {v!r}")
        return v


# ─────────────────────────────────────────────────────────────────────────────
# Package manifest
# ─────────────────────────────────────────────────────────────────────────────

class AwsContext(BaseModel):
    """Optional AWS-specific metadata for a package."""

    region: str | None = None
    databases: list[str] = Field(default_factory=list)
    athena_catalog: str | None = None
    athena_workgroup: str | None = None


class PackageManifest(BaseModel):
    """Schema for ``package.yaml`` at the root of every APM package.

    Example::

        name: aws-athena-orders
        version: 1.0.0
        description: "Skills and tasks for Athena orders analysis"
        author: "Alice"
        tags: [athena, orders, analytics]
        min_apm_version: "0.1.0"
        dependencies: []
        skills:
          - skills/orders_daily.md
        tasks:
          - tasks/daily_refresh.yaml
        aws_context:
          region: us-east-1
          databases: [analytics]
    """

    name: str
    version: str
    description: str
    author: str = ""
    tags: list[str] = Field(default_factory=list)
    min_apm_version: str = "0.1.0"
    dependencies: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    tasks: list[str] = Field(default_factory=list)
    aws_context: AwsContext = Field(default_factory=AwsContext)
    published_at: datetime | None = None

    @field_validator("name")
    @classmethod
    def _validate_name(cls, v: str) -> str:
        v = v.strip().lower()
        if not _PACKAGE_NAME_RE.match(v):
            raise ValueError(
                f"Package name {v!r} must be lowercase alphanumeric "
                "with hyphens/underscores, starting with a letter or "
                "digit, max 64 chars."
            )
        return v

    @field_validator("version", "min_apm_version")
    @classmethod
    def _validate_semver(cls, v: str) -> str:
        v = v.strip()
        if not _SEMVER_RE.match(v):
            raise ValueError(f"Version {v!r} is not valid semver (e.g. 1.2.3)")
        return v


# ─────────────────────────────────────────────────────────────────────────────
# Registry index entry  (one line per package in registry.jsonl)
# ─────────────────────────────────────────────────────────────────────────────

class RegistryEntry(BaseModel):
    """One record in the global ``registry.jsonl`` index file."""

    name: str
    version: str
    description: str
    author: str = ""
    tags: list[str] = Field(default_factory=list)
    skills_count: int = 0
    tasks_count: int = 0
    published_at: datetime = Field(default_factory=_now_utc)
    registry_path: str = ""   # relative path inside the registry repo

    def searchable_text(self) -> str:
        parts = [self.name, self.description, self.author, " ".join(self.tags)]
        return " ".join(p.lower() for p in parts if p)


# ─────────────────────────────────────────────────────────────────────────────
# Installed package state  (~/.apm/installed.jsonl)
# ─────────────────────────────────────────────────────────────────────────────

class InstalledPackage(BaseModel):
    name: str
    version: str
    install_path: Path
    installed_at: datetime = Field(default_factory=_now_utc)
    skills: list[str] = Field(default_factory=list)   # resolved .md paths
    tasks: list[str] = Field(default_factory=list)    # resolved .yaml paths
