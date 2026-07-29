"""Run the active V3 study through one documented command-line interface."""

from __future__ import annotations

import argparse
from collections.abc import Iterable
from pathlib import Path

from fertility_housing.config import DEFAULT_CONFIG, PROJECT_ROOT, StudyConfig, load_study_config
from src.v3_clean_data import clean_sipp_source, write_diagnostics
from src.v3_download_data import build_status_frame, load_manifest, write_status_doc
from src.v3_econometric import run_v3_econometric
from src.v3_event_study import run_v3_event_study
from src.v3_panel import build_panel
from src.v3_publish_evidence import publish_evidence, verify_manifest


PIPELINE_STEPS = ("clean", "panel", "econometric", "event-study", "publish")


def run_data_status(config: StudyConfig) -> None:
    paths = config.paths
    sources = load_manifest(paths.source_manifest, base_dir=paths.root)
    status = build_status_frame(sources, base_dir=paths.root)
    write_status_doc(status, paths.acquisition_status_doc)
    paths.acquisition_status_csv.parent.mkdir(parents=True, exist_ok=True)
    status.to_csv(paths.acquisition_status_csv, index=False)
    print(f"wrote V3 acquisition status: {paths.acquisition_status_doc}")


def run_pipeline(config: StudyConfig, steps: Iterable[str]) -> None:
    paths = config.paths
    selected = tuple(steps)
    unknown = set(selected) - set(PIPELINE_STEPS)
    if unknown:
        raise ValueError(f"Unknown V3 pipeline steps: {sorted(unknown)}")
    if "clean" in selected:
        _, diagnostics = clean_sipp_source(paths.raw_sipp, paths.cleaned_panel, column_map_path=paths.column_map)
        write_diagnostics(diagnostics, paths.tables_dir / "v3_cleaning_summary.csv")
    if "panel" in selected:
        build_panel(paths.cleaned_panel, paths.processed_panel, paths.tables_dir / "v3_panel_summary.csv")
    if "econometric" in selected:
        run_v3_econometric(
            paths.processed_panel,
            paths.tables_dir / "v3_econometric_model_summary.csv",
            paths.tables_dir / "v3_econometric_key_coefficients.csv",
            paths.tables_dir / "v3_econometric_all_coefficients.csv",
            paths.tables_dir / "v3_econometric_sample_summary.csv",
            paths.tables_dir / "v3_identification_diagnostics.csv",
            paths.econometric_notes,
        )
    if "event-study" in selected:
        run_v3_event_study(
            paths.processed_panel,
            paths.tables_dir / "v3_event_study_screen.csv",
            paths.tables_dir / "v3_event_study_summary.csv",
            paths.tables_dir / "v3_event_study_coefficients.csv",
            paths.tables_dir / "v3_event_study_sample.csv",
            paths.event_study_notes,
        )
    if "publish" in selected:
        publish_evidence(paths.published_dir, command="python -m fertility_housing run --study v3")


def _steps_argument(raw_steps: str | None) -> tuple[str, ...]:
    if raw_steps is None:
        return PIPELINE_STEPS
    steps = tuple(step.strip() for step in raw_steps.split(",") if step.strip())
    if not steps:
        raise ValueError("--steps must contain at least one pipeline step")
    return steps


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="fertility-housing 0.1.0")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    subparsers = parser.add_subparsers(dest="command", required=True)

    data = subparsers.add_parser("data", help="Inspect active-study source availability")
    data.add_argument("action", choices=("status",))
    data.add_argument("--study", required=True, choices=("v3",))

    run = subparsers.add_parser("run", help="Run one or more active-study pipeline steps")
    run.add_argument("--study", required=True, choices=("v3",))
    run.add_argument("--steps", help="Comma-separated subset of: clean,panel,econometric,event-study,publish")
    run.add_argument("--dry-run", action="store_true")

    report = subparsers.add_parser("report", help="Build or verify the active-study evidence package")
    report.add_argument("--study", required=True, choices=("v3",))
    report.add_argument("--verify", action="store_true")
    report.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    config = load_study_config(args.study, args.config, args.project_root)
    if args.command == "data":
        run_data_status(config)
        return
    if args.command == "run":
        steps = _steps_argument(args.steps)
        if args.dry_run:
            print(f"V3 pipeline plan: {', '.join(steps)}")
            return
        run_pipeline(config, steps)
        return
    if args.dry_run:
        print("V3 report plan: verify" if args.verify else "V3 report plan: publish")
    elif args.verify:
        verify_manifest(config.paths.published_dir)
        print(f"verified V3 evidence package: {config.paths.published_dir}")
    else:
        publish_evidence(config.paths.published_dir, command="python -m fertility_housing report --study v3")
        print(f"published V3 evidence package: {config.paths.published_dir}")
