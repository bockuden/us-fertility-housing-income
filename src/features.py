"""Build modeling features for the USA state-year panel."""
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd
PROJECT_ROOT = Path(__file__).resolve().parents[1]
KEY_COLUMNS = ["state_fips", "year"]
TARGET = "fertility_rate"
LAG_COLUMNS = ("fertility_rate", "median_household_income", "per_capita_personal_income", "median_gross_rent", "median_home_value", "unemployment_rate", "rent_to_income_ratio", "home_value_to_income_ratio")
CORE_MODEL_COLUMNS = ("fertility_rate", "median_household_income", "median_gross_rent", "median_home_value", "per_capita_personal_income", "unemployment_rate")

def validate_panel(df: pd.DataFrame) -> None:
    missing = [c for c in (*KEY_COLUMNS, TARGET) if c not in df.columns]
    if missing:
        raise ValueError(f"Panel is missing required columns: {missing}")
    if df.duplicated(subset=KEY_COLUMNS).any():
        raise ValueError("Panel has duplicate state-year rows")

def build_feature_catalog(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for column in df.columns:
        if column in {"state_fips", "state_name", "year", TARGET}:
            role = "excluded" if column != TARGET else "target"
        elif column.startswith(f"{TARGET}_"):
            role = "target_history"
        else:
            role = "feature"
        rows.append({"column": column, "role": role, "non_missing_count": int(df[column].notna().sum()), "missing_count": int(df[column].isna().sum()), "dtype": str(df[column].dtype)})
    return pd.DataFrame(rows)

def build_features(input_path: Path, output_path: Path, feature_catalog_path: Path) -> Path:
    if not input_path.exists():
        raise FileNotFoundError(f"Processed panel not found: {input_path}")
    df = pd.read_csv(input_path, dtype={"state_fips": str}).sort_values(KEY_COLUMNS).reset_index(drop=True)
    validate_panel(df)
    grouped = df.groupby("state_fips", group_keys=False)
    for column in LAG_COLUMNS:
        if column not in df.columns:
            continue
        for lag in (1, 2):
            df[f"{column}_lag{lag}"] = grouped[column].shift(lag)
        df[f"{column}_pct_change"] = grouped[column].pct_change(fill_method=None)
        df[f"{column}_ma3"] = grouped[column].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    if {"rent_to_income_ratio", "home_value_to_income_ratio"}.issubset(df.columns):
        df["housing_pressure_index"] = df[["rent_to_income_ratio", "home_value_to_income_ratio"]].mean(axis=1)
    df["model_ready_core"] = df.loc[:, [column for column in CORE_MODEL_COLUMNS if column in df.columns]].notna().all(axis=1)
    validate_panel(df)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    feature_catalog_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    build_feature_catalog(df).to_csv(feature_catalog_path, index=False)
    print(f"feature panel: {output_path} ({len(df)} rows, {len(df.columns)} columns)")
    return output_path

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "data" / "processed" / "us_state_year_panel.csv")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "data" / "processed" / "us_state_year_features.csv")
    parser.add_argument("--feature-catalog", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "feature_catalog.csv")
    return parser.parse_args()

def main() -> None:
    args = parse_args()
    build_features(args.input, args.output, args.feature_catalog)
if __name__ == "__main__":
    main()
