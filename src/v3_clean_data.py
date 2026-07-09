"""Clean V3 raw source inputs into SIPP-ready interim CSV files."""

from __future__ import annotations

import argparse
import csv
import re
from dataclasses import dataclass
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

try:
    from src.clean_data import parse_numeric
except ModuleNotFoundError:  # pragma: no cover - fallback for direct module execution
    from clean_data import parse_numeric  # type: ignore


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class SourceContract:
    input_file: str
    output_file: str
    required_columns: tuple[str, ...]


SOURCE_CONTRACTS: dict[str, SourceContract] = {
    "sipp": SourceContract(
        input_file="sipp_2024_primary_puf.zip",
        output_file="sipp_2024_person_month_clean.csv",
        required_columns=("person_id", "year", "month"),
    ),
}


COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "person_id": ("person_id", "ssuid", "epppnum", "ppnum", "respondent_id", "pid"),
    "household_id": ("household_id", "hhid", "shhldid", "serialno", "household_serial", "ssuid"),
    "year": ("year", "ref_year", "survey_year", "calendar_year"),
    "month": ("month", "ref_month", "survey_month", "month_in_reference_period", "person_month", "srefmon"),
    "age": ("age", "agep", "person_age", "eage"),
    "sex": ("sex", "gender"),
    "marital_status": ("marital_status", "marital", "ms", "marst"),
    "partner_presence": ("partner_presence", "partner", "cohabiting", "spouse_present"),
    "race": ("race", "rac1p", "race_code", "hhrace"),
    "ethnicity": ("ethnicity", "hispan", "hispanic", "hisp_origin"),
    "income": ("income", "household_income", "totinc", "gross_income", "total_income"),
    "employment_status": ("employment_status", "labor_force_status", "employed", "work_status"),
    "education": ("education", "educ", "educational_attainment"),
    "num_children": ("num_children", "children", "own_children", "number_of_children"),
    "household_size": ("household_size", "hhsize", "family_size", "num_people_in_household"),
    "housing_cost": ("housing_cost", "rent", "mortgage", "monthly_housing_cost", "housing_expenditures"),
    "housing_burden": ("housing_burden", "rent_burden", "mortgage_burden", "cost_burden", "grpip"),
    "rooms": ("rooms", "rmsp", "number_of_rooms"),
    "bedrooms": ("bedrooms", "bdsp", "number_of_bedrooms"),
    "crowding": ("crowding", "persons_per_room", "persons_per_bedroom"),
    "tenure": ("tenure", "ownrent", "renter_owner_status"),
    "move_indicator": ("move_indicator", "moved", "move", "residential_change"),
    "birth_event": ("birth_event", "birth", "births", "fertility", "fer", "gave_birth"),
    "weight": ("weight", "final_weight", "person_weight", "survey_weight"),
}


NUMERIC_COLUMNS = {
    "year",
    "month",
    "age",
    "income",
    "household_size",
    "housing_cost",
    "housing_burden",
    "rooms",
    "bedrooms",
    "crowding",
    "move_indicator",
    "birth_event",
    "weight",
}

RENAME_PRIORITY = (
    "person_id",
    "household_id",
    "year",
    "month",
    "age",
    "sex",
    "marital_status",
    "partner_presence",
    "race",
    "ethnicity",
    "income",
    "employment_status",
    "education",
    "num_children",
    "household_size",
    "housing_cost",
    "housing_burden",
    "rooms",
    "bedrooms",
    "crowding",
    "tenure",
    "move_indicator",
    "birth_event",
    "weight",
)


def normalize_name(name: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def read_tabular_file(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Raw file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".zip":
        with ZipFile(path) as archive:
            candidates = [name for name in archive.namelist() if not name.endswith("/")]
            if not candidates:
                raise ValueError(f"No tabular member found inside {path}")
            preferred = [
                name
                for name in candidates
                if Path(name).suffix.lower() in {".csv", ".txt", ".tsv", ".dat", ".psv"}
            ]
            member = sorted(preferred or candidates, key=lambda value: (Path(value).suffix.lower(), len(value)))[0]
            payload = archive.read(member)
            text = payload.decode("utf-8-sig", errors="replace")
            return pd.read_csv(StringIO(text), sep=None if Path(member).suffix.lower() == ".csv" else "|", engine="python", dtype=str)
    if suffix in {".txt", ".dat", ".psv"}:
        return pd.read_csv(path, sep="|", dtype=str)
    if suffix == ".tsv":
        return pd.read_csv(path, sep="\t", dtype=str)
    return pd.read_csv(path, dtype=str)


def load_column_map(path: Path | None) -> dict[str, str]:
    if path is None or not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"canonical_name", "source_column"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Column map is missing columns: {sorted(missing)}")
        mapping: dict[str, str] = {}
        for row in reader:
            canonical = normalize_name(row["canonical_name"])
            source_column = normalize_name(row["source_column"])
            if canonical and source_column:
                mapping[canonical] = source_column
        return mapping


def infer_column_map(df: pd.DataFrame, column_map: dict[str, str] | None = None) -> dict[str, str]:
    normalized_columns = {normalize_name(column): column for column in df.columns}
    explicit = column_map or {}
    resolved: dict[str, str] = {}

    def alias_matches(column_norm: str, alias_norm: str) -> bool:
        if column_norm == alias_norm:
            return True
        column_tokens = set(column_norm.split("_"))
        alias_tokens = set(alias_norm.split("_"))
        overlap = column_tokens & alias_tokens
        return len(overlap) >= 2

    for canonical, aliases in COLUMN_ALIASES.items():
        if canonical in explicit:
            source_column = explicit[canonical]
            if source_column not in normalized_columns and source_column in df.columns:
                resolved[canonical] = source_column
            elif source_column in normalized_columns:
                resolved[canonical] = normalized_columns[source_column]
            continue
        if canonical in normalized_columns:
            resolved[canonical] = normalized_columns[canonical]
            continue
        alias_norms = [normalize_name(alias) for alias in aliases]
        for alias_norm in alias_norms:
            if alias_norm in normalized_columns:
                resolved[canonical] = normalized_columns[alias_norm]
                break
        if canonical not in resolved:
            for column_norm, raw_column in normalized_columns.items():
                if any(alias_norm and alias_matches(column_norm, alias_norm) for alias_norm in alias_norms):
                    resolved[canonical] = raw_column
                    break
    return resolved


def normalize_columns(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    rename_map: dict[str, str] = {}
    used_sources: set[str] = set()
    for canonical in RENAME_PRIORITY:
        source = mapping.get(canonical)
        if source and source not in used_sources:
            rename_map[source] = canonical
            used_sources.add(source)
    for canonical, source in mapping.items():
        if canonical not in RENAME_PRIORITY and source not in used_sources:
            rename_map[source] = canonical
            used_sources.add(source)
    renamed = df.rename(columns=rename_map)
    for canonical in ("person_id", "household_id", "sex", "marital_status", "partner_presence", "race", "ethnicity", "education", "employment_status", "tenure"):
        if canonical in renamed.columns:
            renamed[canonical] = renamed[canonical].fillna("").astype(str).str.strip()
    if "household_id" not in renamed.columns and "person_id" in renamed.columns:
        renamed["household_id"] = renamed["person_id"]
    if "person_id" not in renamed.columns and "household_id" in renamed.columns:
        renamed["person_id"] = renamed["household_id"]
    return renamed


def coerce_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for column in NUMERIC_COLUMNS:
        if column in out.columns:
            out[column] = parse_numeric(out[column])
    if "year" in out.columns:
        out["year"] = out["year"].astype("Int64")
    if "month" in out.columns:
        out["month"] = out["month"].astype("Int64")
    return out


def clean_sipp_source(
    raw_path: Path,
    output_path: Path,
    column_map_path: Path | None = None,
    strict: bool = True,
) -> tuple[Path, dict[str, object]]:
    raw = read_tabular_file(raw_path)
    normalized = normalize_name
    raw = raw.rename(columns={column: normalized(column) for column in raw.columns})
    explicit_map = load_column_map(column_map_path)
    mapping = infer_column_map(raw, explicit_map)
    cleaned = normalize_columns(raw, mapping)
    cleaned = coerce_numeric_columns(cleaned)

    missing = [column for column in SOURCE_CONTRACTS["sipp"].required_columns if column not in cleaned.columns]
    if missing and strict:
        raise ValueError(
            "SIPP raw file is missing required columns: "
            f"{missing}. Fill docs/v3_sipp_column_map_template.csv or pass --column-map."
        )

    if "person_id" not in cleaned.columns:
        cleaned["person_id"] = ""
    cleaned["person_id"] = cleaned["person_id"].fillna("").astype(str).str.strip()
    if "household_id" not in cleaned.columns:
        cleaned["household_id"] = cleaned["person_id"]
    cleaned["household_id"] = cleaned["household_id"].fillna("").astype(str).str.strip()

    if "month" not in cleaned.columns:
        cleaned["month"] = 1
    if "year" not in cleaned.columns:
        raise ValueError("SIPP raw file must contain a year column or a mapped equivalent")

    cleaned["panel_unit"] = "person-month"
    cleaned["time_key"] = cleaned["year"].astype("Int64").astype(str).str.zfill(4) + "-" + cleaned["month"].astype("Int64").astype(str).str.zfill(2)
    cleaned["person_month_id"] = cleaned["person_id"].astype(str) + "::" + cleaned["time_key"]

    ordered_front = [
        "person_id",
        "household_id",
        "year",
        "month",
        "time_key",
        "person_month_id",
        "panel_unit",
    ]
    ordered = ordered_front + [column for column in cleaned.columns if column not in ordered_front]
    cleaned = cleaned[ordered].sort_values(["person_id", "year", "month"], kind="stable")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(output_path, index=False)

    diagnostics = {
        "raw_file": raw_path.as_posix(),
        "output_file": output_path.as_posix(),
        "row_count": int(len(cleaned)),
        "column_count": int(len(cleaned.columns)),
        "matched_columns": sorted(mapping.keys()),
        "missing_required_columns": missing,
        "unique_people": int(cleaned["person_id"].nunique(dropna=True)) if "person_id" in cleaned.columns else None,
        "year_min": int(cleaned["year"].min()) if "year" in cleaned.columns and cleaned["year"].notna().any() else None,
        "year_max": int(cleaned["year"].max()) if "year" in cleaned.columns and cleaned["year"].notna().any() else None,
    }
    return output_path, diagnostics


def write_diagnostics(diagnostics: dict[str, object], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([diagnostics]).to_csv(output_path, index=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-path", type=Path, default=PROJECT_ROOT / "data" / "raw" / SOURCE_CONTRACTS["sipp"].input_file)
    parser.add_argument("--output-path", type=Path, default=PROJECT_ROOT / "data" / "interim" / SOURCE_CONTRACTS["sipp"].output_file)
    parser.add_argument("--column-map", type=Path, default=PROJECT_ROOT / "docs" / "v3_sipp_column_map.csv")
    parser.add_argument("--diagnostics", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "v3_cleaning_summary.csv")
    parser.add_argument("--lenient", action="store_true", help="Allow missing optional columns and keep the panel builder for later stages.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_path, diagnostics = clean_sipp_source(
        args.raw_path,
        args.output_path,
        column_map_path=args.column_map,
        strict=not args.lenient,
    )
    write_diagnostics(diagnostics, args.diagnostics)
    print(f"cleaned SIPP source: {output_path}")


if __name__ == "__main__":
    main()
