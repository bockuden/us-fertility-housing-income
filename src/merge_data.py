"""Merge cleaned USA interim CSV files into a state-year panel."""
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd
PROJECT_ROOT = Path(__file__).resolve().parents[1]
KEY_COLUMNS = ["state_fips", "year"]
DISPLAY_COLUMNS = ["state_fips", "state_name", "year"]

def validate_unique_key(df: pd.DataFrame, source: str) -> None:
    if df.duplicated(subset=KEY_COLUMNS).any():
        raise ValueError(f"{source} has duplicate state-year rows")

def read_csv(path: Path, name: str) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required interim file not found: {path}")
    df = pd.read_csv(path, dtype={"state_fips": str})
    missing = [c for c in DISPLAY_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{name} is missing columns: {missing}")
    validate_unique_key(df, name)
    return df

def safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.mask(denominator == 0)

def run_merge(interim_dir: Path, processed_dir: Path, reports_dir: Path) -> Path:
    panel = read_csv(interim_dir / "fertility_clean.csv", "fertility")
    for name, filename in (("acs", "acs_clean.csv"), ("bea_income", "bea_income_clean.csv"), ("bls_laus", "bls_laus_clean.csv")):
        df = read_csv(interim_dir / filename, name)
        features = [c for c in df.columns if c not in {"state_name"} and c not in KEY_COLUMNS]
        panel = panel.merge(df[KEY_COLUMNS + features], on=KEY_COLUMNS, how="left", validate="one_to_one")
    if {"female_15_44", "total_population"}.issubset(panel.columns):
        panel["female_15_44_share"] = safe_divide(panel["female_15_44"], panel["total_population"])
    if {"median_gross_rent", "median_household_income"}.issubset(panel.columns):
        panel["rent_to_income_ratio"] = safe_divide(panel["median_gross_rent"] * 12, panel["median_household_income"])
    if {"median_home_value", "median_household_income"}.issubset(panel.columns):
        panel["home_value_to_income_ratio"] = safe_divide(panel["median_home_value"], panel["median_household_income"])
    required = ["fertility_rate", "median_household_income", "median_gross_rent", "median_home_value", "per_capita_personal_income", "unemployment_rate"]
    missing = [c for c in required if c not in panel.columns]
    if missing:
        raise ValueError(f"Merged panel is missing required columns: {missing}")
    processed_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    output = processed_dir / "us_state_year_panel.csv"
    panel.sort_values(KEY_COLUMNS).to_csv(output, index=False)
    pd.DataFrame([{"column": c, "missing_count": int(panel[c].isna().sum()), "non_missing_count": int(panel[c].notna().sum())} for c in panel.columns]).to_csv(reports_dir / "missingness.csv", index=False)
    print(f"merged panel: {output} ({len(panel)} rows)")
    return output

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interim-dir", type=Path, default=PROJECT_ROOT / "data" / "interim")
    parser.add_argument("--processed-dir", type=Path, default=PROJECT_ROOT / "data" / "processed")
    parser.add_argument("--reports-dir", type=Path, default=PROJECT_ROOT / "reports" / "tables")
    return parser.parse_args()

def main() -> None:
    args = parse_args()
    run_merge(args.interim_dir, args.processed_dir, args.reports_dir)
if __name__ == "__main__":
    main()
