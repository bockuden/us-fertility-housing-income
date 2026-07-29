"""Load explicit study configuration without scattering V3 paths across commands."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "v3.toml"


@dataclass(frozen=True)
class V3Paths:
    root: Path
    source_manifest: Path
    raw_sipp: Path
    column_map: Path
    cleaned_panel: Path
    processed_panel: Path
    tables_dir: Path
    published_dir: Path
    acquisition_status_doc: Path
    acquisition_status_csv: Path
    econometric_notes: Path
    event_study_notes: Path


@dataclass(frozen=True)
class StudyConfig:
    study_id: str
    title: str
    paths: V3Paths


def _resolve(root: Path, relative_path: str) -> Path:
    return (root / relative_path).resolve()


def load_study_config(study_id: str, config_path: Path = DEFAULT_CONFIG, project_root: Path = PROJECT_ROOT) -> StudyConfig:
    if study_id != "v3":
        raise ValueError(f"Unsupported study: {study_id}. Only active study 'v3' is available.")
    with config_path.open("rb") as handle:
        raw = tomllib.load(handle)
    study = raw.get("study", {})
    paths = raw.get("paths", {})
    if study.get("id") != study_id:
        raise ValueError(f"Config {config_path} does not describe study {study_id}")
    required = {
        "source_manifest",
        "raw_sipp",
        "column_map",
        "cleaned_panel",
        "processed_panel",
        "tables_dir",
        "published_dir",
        "acquisition_status_doc",
        "acquisition_status_csv",
        "econometric_notes",
        "event_study_notes",
    }
    missing = required - set(paths)
    if missing:
        raise ValueError(f"Config {config_path} is missing path keys: {sorted(missing)}")
    resolved_root = project_root.resolve()
    return StudyConfig(
        study_id=study_id,
        title=str(study.get("title", study_id)),
        paths=V3Paths(root=resolved_root, **{name: _resolve(resolved_root, str(paths[name])) for name in required}),
    )
