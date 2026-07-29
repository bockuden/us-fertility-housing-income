"""Publish a privacy-safe, descriptive V3 evidence package."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TABLES_DIR = PROJECT_ROOT / "reports" / "tables"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "published" / "v3"
FORBIDDEN_COLUMNS = {"person_id", "ssuid", "pnum", "eresidenceid", "household_id", "person_month_id"}
TEXT_HASH_SUFFIXES = {".csv", ".json", ".md"}

PUBLISHED_TABLES = {
    "v3_panel_summary.csv": TABLES_DIR / "v3_panel_summary.csv",
    "v3_analysis_sample_summary.csv": TABLES_DIR / "v3_econometric_sample_summary.csv",
    "v3_pooled_model_summary.csv": TABLES_DIR / "v3_econometric_model_summary.csv",
    "v3_pooled_key_coefficients.csv": TABLES_DIR / "v3_econometric_key_coefficients.csv",
    "v3_identification_diagnostics.csv": TABLES_DIR / "v3_identification_diagnostics.csv",
    "v3_event_study_feasibility.csv": TABLES_DIR / "v3_event_study_summary.csv",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            if path.suffix.lower() in TEXT_HASH_SUFFIXES:
                chunk = chunk.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            digest.update(chunk)
    return digest.hexdigest()


def git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def validate_aggregate_table(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    forbidden = sorted(FORBIDDEN_COLUMNS & set(frame.columns))
    if forbidden:
        raise ValueError(f"Refusing to publish identifiers from {path.name}: {forbidden}")
    return frame


def write_overview(output_path: Path) -> None:
    output_path.write_text(
        "# V3 Published Evidence\n\n"
        "This package contains aggregate outputs only; no person-level SIPP records are published.\n\n"
        "The pooled OLS models are descriptive associations. The public SIPP file releases child birth year rather than month, "
        "so the derived monthly birth outcome has zero within-person variation in the analytic sample. Person fixed effects and "
        "the event-study are therefore reported as `not_estimable`, not as causal estimates.\n",
        encoding="utf-8",
    )


def plot_pooled_fit(summary: pd.DataFrame, output_path: Path) -> None:
    pooled = summary.loc[summary["model_type"].eq("pooled_ols")].copy()
    if pooled.empty:
        raise ValueError("No pooled OLS rows available for the published figure")
    labels = pooled["spec_id"].str.replace("pooled_ols_", "", regex=False).str.replace("_", " ", regex=False)
    fig, axis = plt.subplots(figsize=(7, 4))
    bars = axis.bar(labels, pooled["rsquared"], color=["#2f6f62", "#d58b39"])
    axis.set_ylabel("R-squared")
    axis.set_title("V3 pooled descriptive model fit")
    axis.set_ylim(0, max(float(pooled["rsquared"].max()) * 1.35, 0.05))
    for bar, value in zip(bars, pooled["rsquared"], strict=True):
        axis.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{value:.3f}", ha="center", va="bottom")
    axis.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def publish_evidence(
    output_dir: Path = DEFAULT_OUTPUT,
    *,
    command: str = "python src/v3_publish_evidence.py",
) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_files: list[dict[str, object]] = []
    loaded: dict[str, pd.DataFrame] = {}
    for published_name, source_path in PUBLISHED_TABLES.items():
        if not source_path.exists():
            raise FileNotFoundError(f"Required V3 evidence input is missing: {source_path}")
        frame = validate_aggregate_table(source_path)
        if published_name == "v3_pooled_model_summary.csv":
            frame = frame.loc[frame["model_type"].eq("pooled_ols")].copy()
        if published_name == "v3_pooled_key_coefficients.csv":
            frame = frame.loc[frame["model_type"].eq("pooled_ols")].copy()
        destination = output_dir / published_name
        frame.to_csv(destination, index=False)
        loaded[published_name] = frame
        manifest_files.append(
            {
                "path": published_name,
                "sha256": sha256(destination),
                "rows": int(len(frame)),
                "columns": int(len(frame.columns)),
                "source": display_path(source_path),
                "source_sha256": sha256(source_path),
            }
        )

    write_overview(output_dir / "README.md")
    plot_pooled_fit(loaded["v3_pooled_model_summary.csv"], output_dir / "v3_pooled_model_fit.png")
    for path in (output_dir / "README.md", output_dir / "v3_pooled_model_fit.png"):
        manifest_files.append({"path": path.name, "sha256": sha256(path)})

    manifest = {
        "study": "v3_sipp_household_fertility",
        "publication_type": "aggregate_descriptive_evidence",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "git_commit": git_commit(),
        "command": command,
        "privacy": "No person-level SIPP records or identifiers are included.",
        "identification": "TWFE and event-study are not estimable with the public SIPP birth-year outcome.",
        "files": manifest_files,
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    verify_manifest(output_dir)
    return manifest


def verify_manifest(output_dir: Path) -> None:
    manifest_path = output_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for item in manifest["files"]:
        path = output_dir / item["path"]
        if not path.exists() or sha256(path) != item["sha256"]:
            raise ValueError(f"Published evidence hash mismatch: {item['path']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--verify", action="store_true", help="Verify hashes in an existing manifest without rebuilding.")
    args = parser.parse_args()
    if args.verify:
        verify_manifest(args.output_dir)
        print(f"verified V3 evidence package: {args.output_dir}")
    else:
        publish_evidence(args.output_dir)
        print(f"published V3 evidence package: {args.output_dir}")


if __name__ == "__main__":
    main()
