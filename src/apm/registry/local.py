"""Local package store manager.

Installed packages live under ``~/.apm/packages/{name}/{version}/``.
The installed package index is at ``~/.apm/installed.jsonl``.
"""
from __future__ import annotations

from pathlib import Path

from apm.models import InstalledPackage, PackageManifest

APM_HOME = Path.home() / ".apm"
PACKAGES_DIR = APM_HOME / "packages"
INSTALLED_FILE = APM_HOME / "installed.jsonl"


def _ensure_home() -> None:
    APM_HOME.mkdir(parents=True, exist_ok=True)
    PACKAGES_DIR.mkdir(parents=True, exist_ok=True)


def load_installed() -> list[InstalledPackage]:
    _ensure_home()
    if not INSTALLED_FILE.exists():
        return []
    records = []
    for line in INSTALLED_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            records.append(InstalledPackage.model_validate_json(line))
    return records


def save_installed(packages: list[InstalledPackage]) -> None:
    _ensure_home()
    INSTALLED_FILE.write_text(
        "\n".join(p.model_dump_json() for p in packages),
        encoding="utf-8",
    )


def get_installed(name: str) -> InstalledPackage | None:
    for pkg in load_installed():
        if pkg.name == name:
            return pkg
    return None


def register_package(
    manifest: PackageManifest,
    install_path: Path,
) -> InstalledPackage:
    """Add or update an installed package record."""
    skills = sorted(
        str(p) for p in install_path.rglob("*.md")
    )
    tasks = sorted(
        str(p) for p in install_path.rglob("*.yaml")
        if p.name != "package.yaml"
    )
    pkg = InstalledPackage(
        name=manifest.name,
        version=manifest.version,
        install_path=install_path,
        skills=skills,
        tasks=tasks,
    )
    existing = [p for p in load_installed() if p.name != manifest.name]
    existing.append(pkg)
    save_installed(existing)
    return pkg


def unregister_package(name: str) -> bool:
    """Remove a package from the installed index. Returns True if found."""
    existing = load_installed()
    filtered = [p for p in existing if p.name != name]
    if len(filtered) == len(existing):
        return False
    save_installed(filtered)
    return True


def list_installed_skills() -> list[Path]:
    """Return absolute paths to all skill .md files across all packages."""
    paths: list[Path] = []
    for pkg in load_installed():
        for skill_str in pkg.skills:
            p = Path(skill_str)
            if p.exists():
                paths.append(p)
    return paths


def list_installed_tasks() -> list[Path]:
    """Return absolute paths to all task .yaml files across all packages."""
    paths: list[Path] = []
    for pkg in load_installed():
        for task_str in pkg.tasks:
            p = Path(task_str)
            if p.exists():
                paths.append(p)
    return paths
