from __future__ import annotations

import re
import tomllib
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def normalize_package_name(value: str) -> str:
    return re.sub(r"[-_.]+", "-", value).lower()


def requirement_name(requirement: str) -> str:
    return normalize_package_name(re.split(r"[<>=!~\[; ]", requirement, maxsplit=1)[0])


def requirements_file_names(path: Path) -> set[str]:
    names = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith(("#", "-")):
            names.add(requirement_name(stripped))
    return names


def test_constraints_pin_every_declared_dependency():
    project = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    declared = project["project"]["dependencies"] + project["project"]["optional-dependencies"]["dev"]
    constrained = requirements_file_names(PROJECT_ROOT / "constraints-py313.txt")

    assert {requirement_name(item) for item in declared} <= constrained


def test_compatibility_requirements_match_project_dependencies():
    project = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    declared = project["project"]["dependencies"] + project["project"]["optional-dependencies"]["dev"]

    assert requirements_file_names(PROJECT_ROOT / "requirements.txt") == {requirement_name(item) for item in declared}
