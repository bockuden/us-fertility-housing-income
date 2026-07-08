"""Validate and document V2 raw metro-year source inputs."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

try:
    from src.download_data import PROJECT_ROOT, load_dotenv
except ModuleNotFoundError:
    from download_data import PROJECT_ROOT, load_dotenv  # type: ignore


@dataclass(frozen=True)
class V2Source:
    source_id: str
    raw_file: Path
    access: str
    url: str
    role: str
    geography: str
    priority: str
    description: str


@dataclass
class V2SourceStatus:
    source_id: str
    access: str
    raw_file: str
    status: str
    priority: str
    geography: str
    row_count: int | None
    min_year: int | None
    max_year: int | None
    message: str
    url: str


def load_manifest(path: Path) -> list[V2Source]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"source_id", "raw_file", "access", "url", "role", "geography", "priority", "description"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Manifest is missing columns: {sorted(missing)}")
        return [
            V2Source(
                source_id=row["source_id"].strip(),
                raw_file=PROJECT_ROOT / row["raw_file"].strip(),
                access=row["access"].strip().lower(),
                url=row["url"].strip(),
                role=row["role"].strip(),
                geography=row["geography"].strip(),
                priority=row["priority"].strip().lower(),
                description=row["description"].strip(),
            )
            for row in reader
        ]


def summarize_csv(path: Path) -> tuple[int | None, int | None, int | None]:
    try:
        df = pd.read_csv(path, dtype=str)
    except Exception:
        return None, None, None
    row_count = int(len(df))
    if "year" not in df.columns or df.empty:
        return row_count, None, None
    years = pd.to_numeric(df["year"], errors="coerce").dropna()
    if years.empty:
        return row_count, None, None
    return row_count, int(years.min()), int(years.max())


def inspect_source(source: V2Source) -> V2SourceStatus:
    if source.raw_file.exists():
        row_count, min_year, max_year = summarize_csv(source.raw_file)
        return V2SourceStatus(
            source_id=source.source_id,
            access=source.access,
            raw_file=source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
            status="present_local",
            priority=source.priority,
            geography=source.geography,
            row_count=row_count,
            min_year=min_year,
            max_year=max_year,
            message="Raw input is present locally and ready for V2 cleaning/merge work.",
            url=source.url,
        )
    return V2SourceStatus(
        source_id=source.source_id,
        access=source.access,
        raw_file=source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
        status="pending_acquisition",
        priority=source.priority,
        geography=source.geography,
        row_count=None,
        min_year=None,
        max_year=None,
        message=f"Expected V2 raw input is not present yet. Prepare {source.raw_file.name} and rerun validation.",
        url=source.url,
    )


def write_status_doc(results: list[V2SourceStatus], output_path: Path) -> None:
    lines = [
        "# V2 Data Acquisition Status",
        "",
        "This file is generated from the V2 source manifest and reports which raw inputs are already available locally.",
        "",
        "| Source ID | Priority | Access | Geography | Raw file | Status | Years | Rows | Notes | URL |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for result in results:
        years = "-" if result.min_year is None or result.max_year is None else f"{result.min_year}-{result.max_year}"
        rows = "-" if result.row_count is None else str(result.row_count)
        lines.append(
            f"| `{result.source_id}` | `{result.priority}` | `{result.access}` | `{result.geography}` | `{result.raw_file}` | `{result.status}` | {years} | {rows} | {result.message} | {result.url} |"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_download(manifest_path: Path, output_path: Path, strict: bool = False) -> list[V2SourceStatus]:
    load_dotenv()
    sources = load_manifest(manifest_path)
    results = [inspect_source(source) for source in sources]
    write_status_doc(results, output_path)
    if strict:
        missing = [result for result in results if result.status != "present_local"]
        if missing:
            source_ids = [result.source_id for result in missing]
            raise ValueError(f"Missing V2 raw inputs: {source_ids}")
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=PROJECT_ROOT / "data" / "reference" / "v2_data_sources_manifest.csv",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "docs" / "v2_data_acquisition_status.md",
    )
    parser.add_argument("--strict", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_download(args.manifest, args.output, strict=args.strict)


if __name__ == "__main__":
    main()
