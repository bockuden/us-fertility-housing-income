"""Document raw data sources for the USA MVP pipeline."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Source:
    source_id: str
    raw_file: Path
    access: str
    url: str
    description: str


def load_manifest(path: Path) -> list[Source]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"source_id", "raw_file", "access", "url", "description"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Manifest is missing columns: {sorted(missing)}")
        return [
            Source(
                source_id=row["source_id"],
                raw_file=PROJECT_ROOT / row["raw_file"],
                access=row["access"].strip().lower(),
                url=row["url"].strip(),
                description=row["description"].strip(),
            )
            for row in reader
        ]


def write_data_acquisition_doc(sources: list[Source], output_path: Path) -> None:
    lines = [
        "# Data Acquisition",
        "",
        "Raw data files are not committed to git. This file is generated from `data/reference/data_sources_manifest.csv`.",
        "",
        f"Last manifest review date: {date.today().isoformat()}",
        "",
        "| Source ID | Access | Raw file | URL | Description |",
        "| --- | --- | --- | --- | --- |",
    ]
    for source in sources:
        raw_file = source.raw_file.relative_to(PROJECT_ROOT).as_posix()
        lines.append(f"| `{source.source_id}` | {source.access} | `{raw_file}` | {source.url} | {source.description} |")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_download(manifest_path: Path, docs_path: Path, strict: bool) -> None:
    sources = load_manifest(manifest_path)
    write_data_acquisition_doc(sources, docs_path)
    print(f"data acquisition doc: {docs_path}")
    for source in sources:
        print(f"{source.source_id} ({source.access}) -> {source.raw_file}")
    if strict:
        missing = [source for source in sources if not source.raw_file.exists()]
        if missing:
            formatted = "\n".join(f"- {s.source_id}: {s.raw_file.relative_to(PROJECT_ROOT)}" for s in missing)
            raise FileNotFoundError("Missing raw data files:\n" + formatted)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=PROJECT_ROOT / "data" / "reference" / "data_sources_manifest.csv")
    parser.add_argument("--docs", type=Path, default=PROJECT_ROOT / "docs" / "data_acquisition.md")
    parser.add_argument("--strict", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_download(args.manifest, args.docs, args.strict)


if __name__ == "__main__":
    main()
