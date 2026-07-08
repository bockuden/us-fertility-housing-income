"""Clean raw USA source exports into state-year interim CSV files."""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class SourceContract:
    input_file: str
    output_file: str
    required_columns: tuple[str, ...]
    preferred_columns: tuple[str, ...] = ()


SOURCE_CONTRACTS: dict[str, SourceContract] = {
    "fertility": SourceContract("cdc_natality_state_year.csv", "fertility_clean.csv", ("state_fips", "state_name", "year", "fertility_rate"), ("birth_count", "birth_rate")),
    "acs": SourceContract("acs_state_profile.csv", "acs_clean.csv", ("state_fips", "state_name", "year", "median_household_income", "median_gross_rent", "median_home_value", "total_population", "female_15_44")),
    "bea_income": SourceContract("bea_personal_income_state.csv", "bea_income_clean.csv", ("state_fips", "state_name", "year", "per_capita_personal_income")),
    "bls_laus": SourceContract("bls_laus_state.csv", "bls_laus_clean.csv", ("state_fips", "state_name", "year", "unemployment_rate")),
}

COLUMN_ALIASES = {"state": "state_name", "state_code": "state_fips", "fips": "state_fips", "time": "year", "time_period": "year", "births": "birth_count"}
NUMERIC_COLUMNS = {"year", "fertility_rate", "birth_count", "birth_rate", "median_household_income", "median_gross_rent", "median_home_value", "total_population", "female_15_44", "female_population", "per_capita_personal_income", "unemployment_rate"}


def normalize_column_name(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")
    return COLUMN_ALIASES.get(cleaned, cleaned)


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns={column: normalize_column_name(column) for column in df.columns})


def normalize_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value).strip().lower())


def drop_non_data_rows(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "year" in out.columns:
        year_like = parse_numeric(out["year"])
        out = out.loc[year_like.notna()].copy()
    state_candidates = pd.Series(False, index=out.index)
    if "state_name" in out.columns:
        state_candidates = state_candidates | out["state_name"].fillna("").astype(str).str.strip().ne("")
    if "state_fips" in out.columns:
        state_candidates = state_candidates | out["state_fips"].fillna("").astype(str).str.strip().ne("")
    return out.loc[state_candidates].copy()


def load_state_mapping(path: Path) -> pd.DataFrame:
    mapping = pd.read_csv(path, dtype=str).fillna("")
    required = {"state_fips", "state_abbr", "state_name"}
    missing = required - set(mapping.columns)
    if missing:
        raise ValueError(f"State mapping is missing columns: {sorted(missing)}")
    return mapping


def apply_state_mapping(df: pd.DataFrame, mapping: pd.DataFrame) -> pd.DataFrame:
    lookup = {}
    for _, row in mapping.iterrows():
        canonical = {"state_fips": row["state_fips"].zfill(2), "state_name": row["state_name"]}
        for key in (row["state_fips"], row["state_abbr"], row["state_name"]):
            if key:
                lookup[normalize_text(key)] = canonical
                lookup[normalize_text(str(key).lstrip("0"))] = canonical
    out = df.copy()
    fips, names, unmapped = [], [], set()
    for _, row in out.iterrows():
        candidates = []
        if "state_fips" in out.columns:
            candidates.append(row.get("state_fips", ""))
        if "state_name" in out.columns:
            candidates.append(row.get("state_name", ""))
        match = next((lookup[normalize_text(c)] for c in candidates if normalize_text(c) in lookup), None)
        if match is None:
            unmapped.add(" / ".join(str(c) for c in candidates if str(c)))
            fips.append("")
            names.append("")
        else:
            fips.append(match["state_fips"])
            names.append(match["state_name"])
    if unmapped:
        raise ValueError(f"Unmapped states found: {sorted(unmapped)[:10]}")
    out["state_fips"] = fips
    out["state_name"] = names
    return out


def parse_numeric(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.strip().str.replace(",", "", regex=False).str.replace("%", "", regex=False)
    cleaned = cleaned.mask(cleaned.str.lower().isin({"", "nan", "na", "none", "null", ":", "not available"}))
    return pd.to_numeric(cleaned, errors="coerce")


def coerce_types(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "year" in out.columns:
        out["year"] = parse_numeric(out["year"]).astype("Int64")
        if out["year"].isna().any():
            raise ValueError("Could not parse some year values")
        out["year"] = out["year"].astype("int64")
    for column in NUMERIC_COLUMNS - {"year"}:
        if column in out.columns:
            out[column] = parse_numeric(out[column])
    return out


def validate_required_columns(
    df: pd.DataFrame,
    contract: SourceContract,
    source: str,
    allow_mappable_state: bool = False,
) -> None:
    missing = [column for column in contract.required_columns if column not in df.columns]
    if allow_mappable_state and "state_fips" in missing and "state_name" in df.columns:
        missing.remove("state_fips")
    if missing:
        raise ValueError(f"{source} is missing required columns: {missing}")


def validate_unique_key(df: pd.DataFrame, source: str) -> None:
    duplicates = df.duplicated(subset=["state_fips", "year"], keep=False)
    if duplicates.any():
        examples = df.loc[duplicates, ["state_fips", "state_name", "year"]].drop_duplicates().head(10).to_dict("records")
        raise ValueError(f"{source} has duplicate state_fips-year rows: {examples}")


def clean_source(source: str, raw_dir: Path, interim_dir: Path, mapping_path: Path) -> Path:
    contract = SOURCE_CONTRACTS[source]
    input_path = raw_dir / contract.input_file
    output_path = interim_dir / contract.output_file
    if not input_path.exists():
        raise FileNotFoundError(f"Raw input file not found for {source}: {input_path}")
    df = pd.read_csv(input_path, dtype=str)
    df = normalize_columns(df)
    df = drop_non_data_rows(df)
    validate_required_columns(df, contract, source, allow_mappable_state=True)
    df = apply_state_mapping(df, load_state_mapping(mapping_path))
    df = coerce_types(df)
    validate_unique_key(df, source)
    ordered = ["state_fips", "state_name", "year"] + [c for c in df.columns if c not in {"state_fips", "state_name", "year"}]
    df = df[ordered].sort_values(["state_fips", "year"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"cleaned {source}: {output_path} ({len(df)} rows)")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=tuple(SOURCE_CONTRACTS) + ("all",), default="all")
    parser.add_argument("--raw-dir", type=Path, default=PROJECT_ROOT / "data" / "raw")
    parser.add_argument("--interim-dir", type=Path, default=PROJECT_ROOT / "data" / "interim")
    parser.add_argument("--mapping", type=Path, default=PROJECT_ROOT / "data" / "reference" / "state_fips.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sources = SOURCE_CONTRACTS.keys() if args.source == "all" else (args.source,)
    for source in sources:
        clean_source(source, args.raw_dir, args.interim_dir, args.mapping)


if __name__ == "__main__":
    main()
