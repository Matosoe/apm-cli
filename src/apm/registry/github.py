"""GitHub-backed APM registry.

The registry repository layout::

    packages/
        {package_name}/
            {version}/
                package.yaml
                skills/
                    *.md
                tasks/
                    *.yaml
    registry.jsonl          ← global index (one JSON line per package)

Publishing requires a GitHub personal access token in the environment
variable ``APM_GITHUB_TOKEN``.  Read-only operations (search, install) work
against the public GitHub raw-content API without authentication.
"""
from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any

import httpx

from apm.models import PackageManifest, RegistryEntry

REGISTRY_OWNER = "Matosoe"
REGISTRY_REPO = "apm_aws_athena"
REGISTRY_BRANCH = "main"
_RAW_BASE = (
    f"https://raw.githubusercontent.com/{REGISTRY_OWNER}/"
    f"{REGISTRY_REPO}/{REGISTRY_BRANCH}"
)
_API_BASE = f"https://api.github.com/repos/{REGISTRY_OWNER}/{REGISTRY_REPO}"


# ─────────────────────────────────────────────────────────────────────────────
# Low-level helpers
# ─────────────────────────────────────────────────────────────────────────────

def _gh_headers(token: str | None = None) -> dict[str, str]:
    headers: dict[str, str] = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    t = token or os.environ.get("APM_GITHUB_TOKEN")
    if t:
        headers["Authorization"] = f"Bearer {t}"
    return headers


def _raw_get(path: str) -> bytes:
    """Download raw file content from the registry repo (no auth needed)."""
    url = f"{_RAW_BASE}/{path}"
    resp = httpx.get(url, follow_redirects=True, timeout=30)
    resp.raise_for_status()
    return resp.content


def _api_get(path: str, token: str | None = None) -> Any:
    url = f"{_API_BASE}/{path}"
    resp = httpx.get(url, headers=_gh_headers(token), timeout=30)
    resp.raise_for_status()
    return resp.json()


def _api_put(path: str, payload: dict[str, Any], token: str) -> Any:
    url = f"{_API_BASE}/{path}"
    resp = httpx.put(
        url, headers=_gh_headers(token), json=payload, timeout=60
    )
    resp.raise_for_status()
    return resp.json()


# ─────────────────────────────────────────────────────────────────────────────
# Registry read operations (public, no token required)
# ─────────────────────────────────────────────────────────────────────────────

def fetch_registry_index() -> list[RegistryEntry]:
    """Download and parse the global ``registry.jsonl`` index."""
    try:
        raw = _raw_get("registry.jsonl")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            return []
        raise
    entries: list[RegistryEntry] = []
    for line in raw.decode("utf-8").splitlines():
        line = line.strip()
        if line:
            entries.append(RegistryEntry.model_validate_json(line))
    return entries


def search_registry(query: str, limit: int = 10) -> list[RegistryEntry]:
    """Full-text search over the registry index."""
    q = query.lower()
    entries = fetch_registry_index()
    scored = [
        (e, sum(1 for word in q.split() if word in e.searchable_text()))
        for e in entries
    ]
    scored.sort(key=lambda x: x[1], reverse=True)
    return [e for e, score in scored if score > 0][:limit]


def get_package_manifest(name: str, version: str) -> PackageManifest:
    """Fetch and parse the ``package.yaml`` for a specific version."""
    path = f"packages/{name}/{version}/package.yaml"
    import yaml  # lazy import
    raw = _raw_get(path).decode("utf-8")
    data = yaml.safe_load(raw)
    return PackageManifest.model_validate(data)


def download_package(
    name: str,
    version: str,
    dest_dir: Path,
) -> Path:
    """Download all files for a package into *dest_dir* and return the path."""

    manifest = get_package_manifest(name, version)
    pkg_dir = dest_dir / name / version
    pkg_dir.mkdir(parents=True, exist_ok=True)

    # Write the manifest itself
    pkg_yaml_path = f"packages/{name}/{version}/package.yaml"
    yaml_text = _raw_get(pkg_yaml_path).decode("utf-8")
    (pkg_dir / "package.yaml").write_text(yaml_text, encoding="utf-8")

    # Download each skill
    for skill_rel in manifest.skills:
        remote_path = f"packages/{name}/{version}/{skill_rel}"
        content = _raw_get(remote_path)
        local_path = pkg_dir / skill_rel
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(content)

    # Download each task
    for task_rel in manifest.tasks:
        remote_path = f"packages/{name}/{version}/{task_rel}"
        content = _raw_get(remote_path)
        local_path = pkg_dir / task_rel
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(content)

    return pkg_dir


# ─────────────────────────────────────────────────────────────────────────────
# Registry write operations (require APM_GITHUB_TOKEN)
# ─────────────────────────────────────────────────────────────────────────────

def _get_file_sha(path: str, token: str) -> str | None:
    """Return the blob SHA of an existing file, or None if it doesn't exist."""
    try:
        data = _api_get(f"contents/{path}", token=token)
        return data.get("sha")  # type: ignore[union-attr]
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            return None
        raise


def _push_file(
    path: str,
    content: bytes,
    message: str,
    token: str,
) -> None:
    """Create or update a single file in the registry repo."""
    sha = _get_file_sha(path, token)
    payload: dict[str, Any] = {
        "message": message,
        "content": base64.b64encode(content).decode("ascii"),
        "branch": REGISTRY_BRANCH,
    }
    if sha:
        payload["sha"] = sha
    _api_put(f"contents/{path}", payload, token)


def publish_package(package_dir: Path, token: str | None = None) -> None:
    """Upload all package files to the registry repo and update the index.

    Args:
        package_dir: Local directory that contains ``package.yaml``.
        token: GitHub personal access token. Falls back to
            ``APM_GITHUB_TOKEN`` env var.
    """
    import yaml  # lazy import

    tok = token or os.environ.get("APM_GITHUB_TOKEN")
    if not tok:
        raise RuntimeError(
            "GitHub token required for publishing. "
            "Set APM_GITHUB_TOKEN or pass --token."
        )

    manifest_path = package_dir / "package.yaml"
    if not manifest_path.exists():
        raise FileNotFoundError(f"package.yaml not found in {package_dir}")

    data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest = PackageManifest.model_validate(data)

    base_remote = f"packages/{manifest.name}/{manifest.version}"

    # Upload every file in the package directory
    for local_file in sorted(package_dir.rglob("*")):
        if local_file.is_dir():
            continue
        rel = local_file.relative_to(package_dir).as_posix()
        remote_path = f"{base_remote}/{rel}"
        _push_file(
            remote_path,
            local_file.read_bytes(),
            f"chore: publish {manifest.name}@{manifest.version} — {rel}",
            tok,
        )

    # Rebuild and push the global registry index
    existing = fetch_registry_index()
    # Remove old entry for the same name+version if present
    existing = [
        e for e in existing
        if not (e.name == manifest.name and e.version == manifest.version)
    ]
    new_entry = RegistryEntry(
        name=manifest.name,
        version=manifest.version,
        description=manifest.description,
        author=manifest.author,
        tags=manifest.tags,
        skills_count=len(manifest.skills),
        tasks_count=len(manifest.tasks),
        registry_path=base_remote,
    )
    existing.append(new_entry)
    jsonl = "\n".join(e.model_dump_json() for e in existing)
    _push_file(
        "registry.jsonl",
        jsonl.encode("utf-8"),
        f"index: add {manifest.name}@{manifest.version}",
        tok,
    )
