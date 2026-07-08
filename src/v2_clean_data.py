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
    "time": "year",
    "time_period": "year",
}
NUMERIC_COLUMNS = {"year", "births"}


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
    text_columns = [column for column in ["county_name", "state_name", "cbsa_title"] if column in out.columns]
    for column in text_columns:
        out[column] = out[column].astype(str).str.strip()
    return out


def validate_unique_key(df: pd.DataFrame, source: str, key_columns: tuple[str, ...]) -> None:
    duplicates = df.duplicated(subset=list(key_columns), keep=False)
    if duplicates.any():
        examples = df.loc[duplicates, list(key_columns)].drop_duplicates().head(10).to_dict("records")
        raise ValueError(f"{source} has duplicate key rows: {examples}")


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
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sources = SOURCE_CONTRACTS.keys() if args.source == "all" else (args.source,)
    for source in sources:
        clean_source(source, args.raw_dir, args.interim_dir)


if __name__ == "__main__":
    main()
