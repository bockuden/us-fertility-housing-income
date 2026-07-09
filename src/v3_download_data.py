"""Document V3 raw-source availability and download status."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class V3Source:
    source_id: str
    raw_file: Path
    access: str
    url: str
    role: str
    granularity: str
    priority: str
    description: str


def load_manifest(path: Path) -> list[V3Source]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"source_id", "raw_file", "access", "url", "role", "granularity", "priority", "description"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Manifest is missing columns: {sorted(missing)}")
        return [
            V3Source(
                source_id=row["source_id"].strip(),
                raw_file=PROJECT_ROOT / row["raw_file"].strip(),
                access=row["access"].strip().lower(),
                url=row["url"].strip(),
                role=row["role"].strip(),
                granularity=row["granularity"].strip(),
                priority=row["priority"].strip().lower(),
                description=row["description"].strip(),
            )
            for row in reader
        ]


def build_status_frame(sources: list[V3Source]) -> pd.DataFrame:
    rows = []
    for source in sources:
        exists = source.raw_file.exists()
        rows.append(
            {
                "source_id": source.source_id,
                "raw_file": source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
                "access": source.access,
                "priority": source.priority,
                "granularity": source.granularity,
                "status": "present_local" if exists else "missing_local",
                "url": source.url,
                "description": source.description,
            }
        )
    return pd.DataFrame(rows)


def write_status_doc(status_frame: pd.DataFrame, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# V3 Data Acquisition Status",
        "",
        "This document is generated from `data/reference/v3_data_sources_manifest.csv`.",
        "",
        "| source_id | raw_file | access | priority | granularity | status |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for _, row in status_frame.iterrows():
        lines.append(
            f"| {row['source_id']} | {row['raw_file']} | {row['access']} | {row['priority']} | {row['granularity']} | {row['status']} |"
        )
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=PROJECT_ROOT / "data" / "reference" / "v3_data_sources_manifest.csv")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "docs" / "v3_data_acquisition_status.md")
    parser.add_argument("--csv-output", type=Path, default=PROJECT_ROOT / "data" / "reference" / "v3_data_acquisition_status.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sources = load_manifest(args.manifest)
    status_frame = build_status_frame(sources)
    write_status_doc(status_frame, args.output)
    args.csv_output.parent.mkdir(parents=True, exist_ok=True)
    status_frame.to_csv(args.csv_output, index=False)
    print(f"wrote V3 acquisition status: {args.output}")


if __name__ == "__main__":
    main()
