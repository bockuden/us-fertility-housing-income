"""Clean V2 raw inputs into metro-year interim-ready tables."""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

try:
    from src.clean_data import parse_numeric
except ModuleNotFoundError:
    from clean_data import parse_numeric  # type: ignore

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class V2SourceContract:
    input_file: str
    output_file: str
    required_columns: tuple[str, ...]
    key_columns: tuple[str, ...]


SOURCE_CONTRACTS: dict[str, V2SourceContract] = {
    "natality_county": V2SourceContract(
        "cdc_natality_county_year.csv",
        "fertility_county_clean.csv",
        ("county_fips", "county_name", "year", "births"),
        ("county_fips", "year"),
    ),
    "cbsa_crosswalk": V2SourceContract(
        "census_cbsa_delineation_2023.csv",
        "cbsa_crosswalk_clean.csv",
        ("county_fips", "county_name", "state_fips", "state_name", "cbsa_code", "cbsa_title"),
        ("county_fips", "cbsa_code"),
    ),
    "acs_cbsa_1y": V2SourceContract(
        "acs_1y_cbsa_profile.csv",
        "acs_1y_cbsa_clean.csv",
        (
            "cbsa_code",
            "cbsa_title",
            "year",
            "median_household_income",
            "median_gross_rent",
            "median_home_value",
            "total_population",
            "female_15_44",
            "acs_dataset",
        ),
        ("cbsa_code", "year"),
    ),
    "acs_cbsa_5y": V2SourceContract(
        "acs_5y_cbsa_profile.csv",
        "acs_5y_cbsa_clean.csv",
        (
            "cbsa_code",
            "cbsa_title",
            "year",
            "median_household_income",
            "median_gross_rent",
            "median_home_value",
            "total_population",
            "female_15_44",
            "acs_dataset",
        ),
        ("cbsa_code", "year"),
    ),
    "fhfa_hpi_metro": V2SourceContract(
        "fhfa_hpi_metro.csv",
        "fhfa_hpi_metro_clean.csv",
        ("cbsa_code", "cbsa_title", "year", "fhfa_hpi", "fhfa_quarters"),
        ("cbsa_code", "year"),
    ),
    "hud_fmr_metro": V2SourceContract(
        "hud_fmr_metro.csv",
        "hud_fmr_metro_clean.csv",
        ("cbsa_code", "hud_area_code", "hud_area_name", "year", "fmr_2br", "hud_county_rows"),
        ("cbsa_code", "hud_area_code", "year"),
    ),
    "census_bps_cbsa": V2SourceContract(
        "census_bps_cbsa.csv",
        "census_bps_cbsa_clean.csv",
        (
            "cbsa_code",
            "cbsa_title",
            "year",
            "bps_total_units",
            "bps_1_unit",
            "bps_2_units",
            "bps_3_4_units",
            "bps_5plus_units",
            "bps_5plus_structures",
            "bps_source_file",
        ),
        ("cbsa_code", "year"),
    ),
    "bls_laus_metro": V2SourceContract(
        "bls_laus_metro.csv",
        "bls_laus_metro_clean.csv",
        ("cbsa_code", "cbsa_title", "state_fips", "year", "unemployment_rate", "laus_months"),
        ("cbsa_code", "year"),
    ),
    "bls_qcew_metro": V2SourceContract(
        "bls_qcew_metro.csv",
        "bls_qcew_metro_clean.csv",
        (
            "cbsa_code",
            "cbsa_title",
            "qcew_area_fips",
            "year",
            "annual_avg_estabs",
            "annual_avg_emplvl",
            "total_annual_wages",
            "annual_avg_wkly_wage",
            "avg_annual_pay",
        ),
        ("cbsa_code", "year"),
    ),
}

COLUMN_ALIASES = {
    "county_code": "county_fips",
    "county_fips_code": "county_fips",
    "county_fips_2020": "county_fips",
    "county": "county_name",
    "county_name_county_equivalent": "county_name",
    "county_or_county_equivalent": "county_name",
    "state_code": "state_fips",
    "state_fips_code": "state_fips",
    "state": "state_name",
    "cbsa": "cbsa_code",
    "cbsa_code_1": "cbsa_code",
    "cbsa_title_name": "cbsa_title",
    "metropolitan_statistical_area_micropolitan_statistical_area_code": "cbsa_code",
    "metropolitan_statistical_area_micropolitan_statistical_area_title": "cbsa_title",
    "birth_count": "births",
    "births_count": "births",
    "annual_avg_weekly_wage": "annual_avg_wkly_wage",
    "time": "year",
    "time_period": "year",
}
NUMERIC_COLUMNS = {
    "year",
    "births",
    "median_household_income",
    "median_gross_rent",
    "median_home_value",
    "total_population",
    "female_15_44",
    "fhfa_hpi",
    "fhfa_quarters",
    "fmr_2br",
    "hud_county_rows",
    "bps_total_units",
    "bps_1_unit",
    "bps_2_units",
    "bps_3_4_units",
    "bps_5plus_units",
    "bps_5plus_structures",
    "unemployment_rate",
    "laus_months",
    "annual_avg_estabs",
    "annual_avg_emplvl",
    "total_annual_wages",
    "annual_avg_wkly_wage",
    "avg_annual_pay",
}


def normalize_column_name(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")
    return COLUMN_ALIASES.get(cleaned, cleaned)


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns={column: normalize_column_name(column) for column in df.columns})


def validate_required_columns(df: pd.DataFrame, contract: V2SourceContract, source: str) -> None:
    missing = [column for column in contract.required_columns if column not in df.columns]
    if missing:
        raise ValueError(f"{source} is missing required columns: {missing}")


def normalize_code_series(series: pd.Series, width: int) -> pd.Series:
    cleaned = series.astype(str).str.extract(r"(\d+)")[0].fillna("")
    cleaned = cleaned.str.zfill(width)
    cleaned = cleaned.mask(cleaned.eq("0" * width))
    return cleaned


def drop_non_data_rows(df: pd.DataFrame, source: str) -> pd.DataFrame:
    out = df.copy()
    if source == "natality_county" and "year" in out.columns:
        out = out.loc[parse_numeric(out["year"]).notna()].copy()
    if source == "cbsa_crosswalk" and "cbsa_code" in out.columns:
        out = out.loc[normalize_code_series(out["cbsa_code"], 5).notna()].copy()
    if source == "census_bps_cbsa" and "year" in out.columns:
        out = out.loc[parse_numeric(out["year"]).notna()].copy()
    return out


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


def standardize_geography(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "county_fips" in out.columns:
        out["county_fips"] = normalize_code_series(out["county_fips"], 5)
    if "state_fips" in out.columns:
        out["state_fips"] = normalize_code_series(out["state_fips"], 2)
    if "cbsa_code" in out.columns:
        out["cbsa_code"] = normalize_code_series(out["cbsa_code"], 5)
    text_columns = [
        column
        for column in ["county_name", "state_name", "cbsa_title", "hud_area_code", "hud_area_name", "acs_dataset", "bps_source_file", "qcew_area_fips"]
        if column in out.columns
    ]
    for column in text_columns:
        out[column] = out[column].astype(str).str.strip()
    return out


def validate_unique_key(df: pd.DataFrame, source: str, key_columns: tuple[str, ...]) -> None:
    duplicates = df.duplicated(subset=list(key_columns), keep=False)
    if duplicates.any():
        examples = df.loc[duplicates, list(key_columns)].drop_duplicates().head(10).to_dict("records")
        raise ValueError(f"{source} has duplicate key rows: {examples}")


def collapse_source_duplicates(df: pd.DataFrame, source: str, key_columns: tuple[str, ...]) -> pd.DataFrame:
    if source != "cbsa_crosswalk":
        return df
    duplicates = df.duplicated(subset=list(key_columns), keep=False)
    if not duplicates.any():
        return df
    aggregations = {
        column: "first"
        for column in df.columns
        if column not in key_columns
    }
    return df.groupby(list(key_columns), as_index=False).agg(aggregations)


def clean_source(source: str, raw_dir: Path, interim_dir: Path) -> Path:
    contract = SOURCE_CONTRACTS[source]
    input_path = raw_dir / contract.input_file
    output_path = interim_dir / contract.output_file
    if not input_path.exists():
        raise FileNotFoundError(f"Raw input file not found for {source}: {input_path}")

    df = pd.read_csv(input_path, dtype=str)
    df = normalize_columns(df)
    df = drop_non_data_rows(df, source)
    validate_required_columns(df, contract, source)
    df = standardize_geography(df)
    df = coerce_types(df)
    df = df.drop_duplicates().copy()
    df = collapse_source_duplicates(df, source, contract.key_columns)
    validate_unique_key(df, source, contract.key_columns)

    ordered = list(dict.fromkeys([*contract.key_columns, *contract.required_columns, *df.columns]))
    df = df[ordered].sort_values(list(contract.key_columns)).reset_index(drop=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"cleaned {source}: {output_path} ({len(df)} rows)")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=tuple(SOURCE_CONTRACTS) + ("all",), default="all")
    parser.add_argument("--raw-dir", type=Path, default=PROJECT_ROOT / "data" / "raw")
    parser.add_argument("--interim-dir", type=Path, default=PROJECT_ROOT / "data" / "interim")
    parser.add_argument("--skip-missing", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sources = SOURCE_CONTRACTS.keys() if args.source == "all" else (args.source,)
    for source in sources:
        try:
            clean_source(source, args.raw_dir, args.interim_dir)
        except FileNotFoundError:
            if not args.skip_missing:
                raise
            print(f"skipped {source}: raw input is missing")


if __name__ == "__main__":
    main()
