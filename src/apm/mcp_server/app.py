"""Generic APM MCP server.

Exposes skills and tasks installed via ``apm install`` as MCP tools.
No AWS/Athena-specific logic here — everything comes from installed packages.

Start with::

    apm mcp-serve
    # or directly:
    python -m apm.mcp_server.app
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from apm.loader import load_all_skills, load_all_tasks, search_skills
from apm.registry.local import (
    list_installed_skills,
    list_installed_tasks,
    load_installed,
)

app = FastMCP(
    name="apm-mcp-server",
    instructions=(
        "APM MCP Server — dynamically loads skills and tasks from packages "
        "installed via `apm install`. Use `apm_search_skills` to find "
        "relevant knowledge before querying external systems."
    ),
)

# ─────────────────────────────────────────────────────────────────────────────
# Skills tools
# ─────────────────────────────────────────────────────────────────────────────


@app.tool()
def apm_search_skills(query: str, limit: int = 5) -> dict:
    """Search all installed skill packages for skills matching the query.

    Perform full-text search over skill titles, summaries, tags and
    descriptions.  Returns up to *limit* matching skills with their
    metadata and content body.

    Args:
        query: Natural language or keyword query.
        limit: Maximum number of results to return (default 5).
    """
    all_skills = load_all_skills(list_installed_skills())
    matches = search_skills(all_skills, query, limit=limit)
    return {
        "query": query,
        "total_installed": len(all_skills),
        "matches": [
            {
                "skill_id": s.frontmatter.skill_id,
                "title": s.frontmatter.title,
                "summary": s.frontmatter.summary,
                "database_name": s.frontmatter.database_name,
                "table_name": s.frontmatter.table_name,
                "tags": s.frontmatter.tags,
                "package": s.frontmatter.apm_package,
            }
            for s in matches
        ],
    }


@app.tool()
def apm_get_skill(skill_id: str) -> dict:
    """Retrieve the full content of an installed skill by its skill_id.

    Returns the complete markdown content including all query examples,
    column descriptions and business context from the skill file.

    Args:
        skill_id: Unique skill identifier, e.g. ``analytics.orders_daily``.
    """
    all_skills = load_all_skills(list_installed_skills())
    skill = next(
        (s for s in all_skills if s.frontmatter.skill_id == skill_id), None
    )
    if skill is None:
        installed_ids = [s.frontmatter.skill_id for s in all_skills]
        return {
            "error": f"Skill '{skill_id}' not found.",
            "installed_skill_ids": installed_ids,
        }
    return {
        "skill_id": skill.frontmatter.skill_id,
        "title": skill.frontmatter.title,
        "summary": skill.frontmatter.summary,
        "database_name": skill.frontmatter.database_name,
        "table_name": skill.frontmatter.table_name,
        "tags": skill.frontmatter.tags,
        "package": skill.frontmatter.apm_package,
        "content": skill.body,
    }


@app.tool()
def apm_list_skills() -> dict:
    """List all skills available from installed APM packages.

    Returns skill metadata for every skill found in the local package store.
    Use ``apm_get_skill`` to fetch the full content of a specific skill.
    """
    all_skills = load_all_skills(list_installed_skills())
    return {
        "total": len(all_skills),
        "skills": [
            {
                "skill_id": s.frontmatter.skill_id,
                "title": s.frontmatter.title,
                "summary": s.frontmatter.summary,
                "tags": s.frontmatter.tags,
                "package": s.frontmatter.apm_package,
            }
            for s in all_skills
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Tasks tools
# ─────────────────────────────────────────────────────────────────────────────


@app.tool()
def apm_list_tasks() -> dict:
    """List all tasks available from installed APM packages.

    Returns task metadata (id, name, description, tags) for every task
    installed via ``apm install``.
    """
    all_tasks = load_all_tasks(list_installed_tasks())
    return {
        "total": len(all_tasks),
        "tasks": [
            {
                "id": t.id,
                "name": t.name,
                "description": t.description,
                "tags": t.tags,
                "steps_count": len(t.steps),
            }
            for t in all_tasks
        ],
    }


@app.tool()
def apm_get_task(task_id: str) -> dict:
    """Retrieve the full definition of an installed task by its task id.

    Returns the complete task definition including all steps, tool names
    and arguments, ready for the agent to execute.

    Args:
        task_id: Unique task identifier, e.g. ``daily_catalog_refresh``.
    """
    all_tasks = load_all_tasks(list_installed_tasks())
    task = next((t for t in all_tasks if t.id == task_id), None)
    if task is None:
        ids = [t.id for t in all_tasks]
        return {"error": f"Task '{task_id}' not found.", "available_ids": ids}
    return {
        "id": task.id,
        "name": task.name,
        "description": task.description,
        "tags": task.tags,
        "stop_on_failure": task.stop_on_failure,
        "steps": [
            {
                "tool": step.tool,
                "arguments": step.arguments,
                "description": step.description,
            }
            for step in task.steps
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Package management tools
# ─────────────────────────────────────────────────────────────────────────────


@app.tool()
def apm_list_packages() -> dict:
    """List all APM packages currently installed in the local package store.

    Returns package name, version, number of skills and tasks for each.
    """
    packages = load_installed()
    return {
        "total": len(packages),
        "packages": [
            {
                "name": p.name,
                "version": p.version,
                "skills_count": len(p.skills),
                "tasks_count": len(p.tasks),
                "install_path": str(p.install_path),
                "installed_at": p.installed_at.isoformat(),
            }
            for p in packages
        ],
    }


@app.tool()
def apm_route_request(user_request: str, limit: int = 3) -> dict:
    """Route a natural language request to the most relevant skill or task.

    Searches both skills and tasks and returns a routing recommendation
    so the agent knows whether to use a skill (read knowledge) or
    execute a task (run a workflow).

    Args:
        user_request: The user's natural language request.
        limit: Number of candidates to return per category (default 3).
    """
    all_skills = load_all_skills(list_installed_skills())
    all_tasks = load_all_tasks(list_installed_tasks())

    matched_skills = search_skills(all_skills, user_request, limit=limit)

    q = user_request.lower().split()

    def task_score(t) -> int:
        text = f"{t.id} {t.name} {t.description} {' '.join(t.tags)}".lower()
        return sum(1 for w in q if w in text)

    matched_tasks = sorted(all_tasks, key=task_score, reverse=True)
    matched_tasks = [t for t in matched_tasks if task_score(t) > 0][:limit]

    route = "skill" if matched_skills else (
        "task" if matched_tasks else "unknown"
    )

    return {
        "route": route,
        "reason": (
            "Found matching skill knowledge"
            if route == "skill"
            else "Found matching task workflow"
            if route == "task"
            else "No installed packages match this request"
        ),
        "skill_matches": [
            {
                "skill_id": s.frontmatter.skill_id,
                "title": s.frontmatter.title,
                "summary": s.frontmatter.summary,
            }
            for s in matched_skills
        ],
        "task_matches": [
            {"id": t.id, "name": t.name, "description": t.description}
            for t in matched_tasks
        ],
    }


if __name__ == "__main__":
    app.run()
