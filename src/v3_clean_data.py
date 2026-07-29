"""Clean V3 raw source inputs into SIPP-ready interim CSV files."""

from __future__ import annotations

import argparse
import csv
import re
from dataclasses import dataclass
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
    "person_id": ("person_id", "respondent_id", "pid"),
    "household_id": ("household_id", "hhid", "shhldid", "serialno", "household_serial"),
    "ssuid": ("ssuid", "survey_unit_id"),
    "pnum": ("pnum", "person_number"),
    "eresidenceid": ("eresidenceid", "residence_id"),
    "panel_year": ("panel_year", "spanel"),
    "year": ("year", "panel_year", "ref_year", "survey_year", "calendar_year", "release_year", "spanel"),
    "month": ("month", "ref_month", "survey_month", "month_in_reference_period", "person_month", "srefmon", "monthcode"),
    "reference_month": ("reference_month", "monthcode"),
    "panel_wave": ("panel_wave", "swave"),
    "age": ("age", "agep", "person_age", "eage", "tage"),
    "sex": ("sex", "gender", "esex"),
    "marital_status": ("marital_status", "marital", "ms", "marst"),
    "partner_presence": ("partner_presence", "partner", "cohabiting", "spouse_present"),
    "race": ("race", "rac1p", "race_code", "hhrace", "erace"),
    "ethnicity": ("ethnicity", "hispan", "hispanic", "hisp_origin", "eorigin"),
    "income": ("income", "household_income", "totinc", "gross_income", "total_income", "tptotinc"),
    "employment_status": ("employment_status", "labor_force_status", "employed", "work_status"),
    "education": ("education", "educ", "educational_attainment", "eeduc"),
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
    "children_ever_born": ("children_ever_born", "tceb"),
    "first_birth_year": ("first_birth_year", "tyear_fb"),
    "age_at_first_birth": ("age_at_first_birth", "tage_fb"),
    "weight": ("weight", "final_weight", "person_weight", "survey_weight"),
    "base_weight": ("base_weight", "wpfinwgt"),
    "survey_universe": ("survey_universe", "rin_univ"),
}


NUMERIC_COLUMNS = {
    "year",
    "month",
    "panel_year",
    "panel_wave",
    "reference_month",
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
    "children_ever_born",
    "first_birth_year",
    "age_at_first_birth",
    "weight",
    "base_weight",
}

RENAME_PRIORITY = (
    "ssuid",
    "pnum",
    "eresidenceid",
    "person_id",
    "household_id",
    "panel_year",
    "year",
    "month",
    "reference_month",
    "panel_wave",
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
    "children_ever_born",
    "first_birth_year",
    "age_at_first_birth",
    "weight",
    "base_weight",
    "survey_universe",
)


def normalize_name(name: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def build_usecols(path: Path, explicit_columns: set[str] | None = None) -> list[str] | None:
    if path.suffix.lower() != ".zip":
        return None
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
        with archive.open(member) as handle:
            header = pd.read_csv(handle, sep="|", nrows=0, dtype=str)
    wanted_norms = {normalize_name(column) for column in COLUMN_ALIASES}
    for aliases in COLUMN_ALIASES.values():
        wanted_norms.update(normalize_name(alias) for alias in aliases)
    if explicit_columns:
        wanted_norms.update(normalize_name(column) for column in explicit_columns)
    wanted_norms.update(
        {
            "ssuid",
            "pnum",
            "eresidenceid",
            "spanel",
            "swave",
            "monthcode",
            "wpfinwgt",
            "rin_univ",
            "tceb",
            "tyear_fb",
            "tage_fb",
            "tage",
            "tage_ehc",
            "esex",
            "erace",
            "eorigin",
            "eeduc",
            "tptotinc",
            "tretmort",
            "thinc_rent",
            "thval_rent",
            "tdebt_rent",
            "teq_rent",
            "tmover",
            "amover",
            "etenure",
            "atenure",
            "erelrpe",
            "aprebirthint",
            "tprebirthint",
            "ebirthwork",
            "abirthwork",
        }
    )
    return [column for column in header.columns if normalize_name(column) in wanted_norms]


def read_tabular_file(path: Path, usecols: list[str] | None = None) -> pd.DataFrame:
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
            with archive.open(member) as handle:
                return pd.read_csv(handle, sep="|", dtype=str, encoding="utf-8-sig", usecols=usecols)
    if suffix in {".txt", ".dat", ".psv"}:
        return pd.read_csv(path, sep="|", dtype=str, usecols=usecols)
    if suffix == ".tsv":
        return pd.read_csv(path, sep="\t", dtype=str, usecols=usecols)
    return pd.read_csv(path, dtype=str, usecols=usecols)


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
    for canonical in (
        "person_id",
        "household_id",
        "sex",
        "marital_status",
        "partner_presence",
        "race",
        "ethnicity",
        "education",
        "employment_status",
        "tenure",
    ):
        if canonical in renamed.columns:
            renamed[canonical] = renamed[canonical].fillna("").astype(str).str.strip()
    return renamed


def build_identity_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    fallback_person_id = pd.Series("", index=out.index, dtype="string")
    if "person_id" in out.columns:
        fallback_person_id = out["person_id"].fillna("").astype(str).str.strip()

    if "ssuid" in out.columns and "pnum" in out.columns:
        ssuid = out["ssuid"].fillna("").astype(str).str.strip()
        pnum = out["pnum"].fillna("").astype(str).str.strip()
        complete_composite = ssuid.ne("") & pnum.ne("")
        person_parts = ssuid + "-" + pnum
        out["person_id"] = fallback_person_id.where(~complete_composite, person_parts)
    elif "person_id" in out.columns:
        out["person_id"] = fallback_person_id

    if "ssuid" in out.columns:
        ssuid = out["ssuid"].fillna("").astype(str).str.strip()
        household_parts = ssuid
        if "eresidenceid" in out.columns:
            residence_id = out["eresidenceid"].fillna("").astype(str).str.strip()
            complete_composite = ssuid.ne("") & residence_id.ne("")
            composite = ssuid + "-" + residence_id
            household_parts = household_parts.where(~complete_composite, composite)
        if "household_id" not in out.columns:
            out["household_id"] = household_parts
        else:
            current = out["household_id"].fillna("").astype(str).str.strip()
            out["household_id"] = current.where(ssuid.eq(""), household_parts)
    elif "household_id" in out.columns:
        out["household_id"] = out["household_id"].fillna("").astype(str).str.strip()
    return out


def build_time_columns(df: pd.DataFrame, default_year: int) -> pd.DataFrame:
    out = df.copy()
    if "panel_year" in out.columns and "year" not in out.columns:
        out["year"] = out["panel_year"]
    if "reference_month" in out.columns and "month" not in out.columns:
        out["month"] = out["reference_month"]
    if "year" not in out.columns:
        out["year"] = default_year
    if "month" not in out.columns:
        out["month"] = 1
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    out["month"] = pd.to_numeric(out["month"], errors="coerce").astype("Int64")
    if "panel_year" not in out.columns:
        out["panel_year"] = out["year"]
    if "panel_wave" not in out.columns:
        out["panel_wave"] = pd.Series(pd.NA, index=out.index, dtype="Int64")
    if "reference_month" not in out.columns:
        out["reference_month"] = out["month"]
    return out


def coerce_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for column in NUMERIC_COLUMNS:
        if column in out.columns:
            out[column] = parse_numeric(out[column])
    for column in ("year", "month", "panel_year", "panel_wave", "reference_month", "children_ever_born", "first_birth_year", "age_at_first_birth"):
        if column in out.columns:
            out[column] = out[column].astype("Int64")
    return out


def derive_fertility_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "children_ever_born" in out.columns:
        out["birth_history"] = out["children_ever_born"].notna() & out["children_ever_born"].gt(0)
        out["birth_history"] = out["birth_history"].astype("Int64")
    else:
        out["birth_history"] = pd.Series(pd.NA, index=out.index, dtype="Int64")

    if "birth_event" in out.columns:
        out["birth_event"] = pd.to_numeric(out["birth_event"], errors="coerce").astype("Int64")
    elif "first_birth_year" in out.columns:
        first_birth_year = pd.to_numeric(out["first_birth_year"], errors="coerce")
        year = pd.to_numeric(out["year"], errors="coerce")
        out["birth_event"] = (first_birth_year.notna() & year.notna() & first_birth_year.eq(year)).astype("Int64")
    else:
        out["birth_event"] = pd.Series(pd.NA, index=out.index, dtype="Int64")
    return out


def clean_sipp_source(
    raw_path: Path,
    output_path: Path,
    column_map_path: Path | None = None,
    default_year: int = 2024,
    strict: bool = True,
) -> tuple[Path, dict[str, object]]:
    usecols = build_usecols(raw_path)
    raw = read_tabular_file(raw_path, usecols=usecols)
    raw = raw.rename(columns={column: normalize_name(column) for column in raw.columns})
    explicit_map = load_column_map(column_map_path)
    mapping = infer_column_map(raw, explicit_map)
    cleaned = normalize_columns(raw, mapping)
    cleaned = build_identity_columns(cleaned)
    cleaned = build_time_columns(cleaned, default_year=default_year)
    cleaned = coerce_numeric_columns(cleaned)
    cleaned = derive_fertility_columns(cleaned)

    if "weight" not in cleaned.columns and "base_weight" in cleaned.columns:
        cleaned["weight"] = cleaned["base_weight"]

    missing = [column for column in SOURCE_CONTRACTS["sipp"].required_columns if column not in cleaned.columns]
    if missing and strict:
        raise ValueError(
            "SIPP raw file is missing required columns: "
            f"{missing}. Fill docs/v3_sipp_column_map_template.csv or pass --column-map."
        )

    cleaned["panel_unit"] = "person-month"
    cleaned["time_key"] = cleaned["year"].astype("Int64").astype(str).str.zfill(4) + "-" + cleaned["month"].astype("Int64").astype(str).str.zfill(2)
    cleaned["person_month_id"] = cleaned["person_id"].astype(str) + "::" + cleaned["time_key"]

    ordered_front = [
        "person_id",
        "household_id",
        "ssuid",
        "pnum",
        "eresidenceid",
        "panel_year",
        "panel_wave",
        "year",
        "month",
        "age",
        "reference_month",
        "time_key",
        "person_month_id",
        "panel_unit",
        "birth_history",
        "birth_event",
    ]
    ordered = [column for column in ordered_front if column in cleaned.columns] + [column for column in cleaned.columns if column not in ordered_front]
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
        "panel_year_min": int(cleaned["panel_year"].min()) if "panel_year" in cleaned.columns and cleaned["panel_year"].notna().any() else None,
        "panel_year_max": int(cleaned["panel_year"].max()) if "panel_year" in cleaned.columns and cleaned["panel_year"].notna().any() else None,
        "birth_event_rows": int(cleaned["birth_event"].fillna(0).sum()) if "birth_event" in cleaned.columns else None,
        "birth_history_rows": int(cleaned["birth_history"].fillna(0).sum()) if "birth_history" in cleaned.columns else None,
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
    parser.add_argument("--default-year", type=int, default=2024)
    parser.add_argument("--diagnostics", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "v3_cleaning_summary.csv")
    parser.add_argument("--lenient", action="store_true", help="Allow missing optional columns and keep the panel builder for later stages.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_path, diagnostics = clean_sipp_source(
        args.raw_path,
        args.output_path,
        column_map_path=args.column_map,
        default_year=args.default_year,
        strict=not args.lenient,
    )
    write_diagnostics(diagnostics, args.diagnostics)
    print(f"cleaned SIPP source: {output_path}")


if __name__ == "__main__":
    main()
