"""Build modeling features for the V2 metro-year CBSA panel."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
KEY_COLUMNS = ["cbsa_code", "year"]
TARGET = "fertility_rate"
LAG_COLUMNS = (
    "fertility_rate",
    "birth_rate",
    "births",
    "median_household_income",
    "median_gross_rent",
    "median_home_value",
    "fhfa_hpi",
    "fmr_2br",
    "residential_permits_total",
    "permit_rate_per_1000_population",
    "unemployment_rate",
    "qcew_employment",
    "qcew_average_weekly_wage",
    "qcew_average_annual_pay",
    "rent_to_income_ratio",
    "home_value_to_income_ratio",
)
CHANGE_COLUMNS = (
    "births",
    "fertility_rate",
    "birth_rate",
    "median_household_income",
    "median_gross_rent",
    "median_home_value",
    "fhfa_hpi",
    "fmr_2br",
    "residential_permits_total",
    "permit_rate_per_1000_population",
    "unemployment_rate",
    "qcew_employment",
    "qcew_average_weekly_wage",
    "qcew_average_annual_pay",
    "rent_to_income_ratio",
    "home_value_to_income_ratio",
)
LOG_COLUMNS = (
    "births",
    "total_population",
    "female_15_44",
    "median_household_income",
    "median_gross_rent",
    "median_home_value",
    "fhfa_hpi",
    "fmr_2br",
    "residential_permits_total",
    "permit_rate_per_1000_population",
    "qcew_employment",
    "qcew_total_annual_wages",
    "qcew_average_weekly_wage",
    "qcew_average_annual_pay",
)
WINSORIZE_COLUMNS = (
    "rent_to_income_ratio",
    "home_value_to_income_ratio",
    "price_to_rent_ratio",
    "permit_rate_per_1000_population",
    "multifamily_permit_share",
    "fiveplus_permit_share",
    "qcew_pay_to_income_ratio",
    "fmr_to_qcew_pay_ratio",
)
CORE_MODEL_COLUMNS = (
    "fertility_rate",
    "median_household_income",
    "median_gross_rent",
    "median_home_value",
    "fhfa_hpi",
    "fmr_2br",
    "residential_permits_total",
    "unemployment_rate",
    "qcew_employment",
    "total_population",
    "female_15_44",
)


def validate_panel(df: pd.DataFrame) -> None:
    missing = [column for column in (*KEY_COLUMNS, TARGET) if column not in df.columns]
    if missing:
        raise ValueError(f"V2 panel is missing required columns: {missing}")
    if df.duplicated(subset=KEY_COLUMNS).any():
        raise ValueError("V2 panel has duplicate cbsa-year rows")


def safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.mask(denominator == 0)


def compute_log1p(series: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    return np.log1p(numeric.where(numeric >= 0))


def winsorize_series(series: pd.Series, lower_quantile: float = 0.01, upper_quantile: float = 0.99) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    non_missing = numeric.dropna()
    if non_missing.empty:
        return numeric
    lower = non_missing.quantile(lower_quantile)
    upper = non_missing.quantile(upper_quantile)
    return numeric.clip(lower=lower, upper=upper)


def add_ratio_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["births_per_1000_women_15_44"] = safe_divide(out["births"] * 1000, out["female_15_44"])
    out["rent_to_income_ratio"] = safe_divide(out["median_gross_rent"] * 12, out["median_household_income"])
    out["home_value_to_income_ratio"] = safe_divide(out["median_home_value"], out["median_household_income"])
    out["price_to_rent_ratio"] = safe_divide(out["median_home_value"], out["median_gross_rent"] * 12)
    out["permit_rate_per_1000_population"] = safe_divide(out["residential_permits_total"] * 1000, out["total_population"])
    out["single_family_permit_share"] = safe_divide(out["residential_permits_1_unit"], out["residential_permits_total"])
    out["multifamily_permit_share"] = safe_divide(
        out["residential_permits_2_units"] + out["residential_permits_3_4_units"] + out["residential_permits_5plus_units"],
        out["residential_permits_total"],
    )
    out["fiveplus_permit_share"] = safe_divide(out["residential_permits_5plus_units"], out["residential_permits_total"])
    out["qcew_pay_to_income_ratio"] = safe_divide(out["qcew_average_annual_pay"], out["median_household_income"])
    out["fmr_to_qcew_pay_ratio"] = safe_divide(out["fmr_2br"] * 12, out["qcew_average_annual_pay"])
    out["housing_cost_index"] = out[["rent_to_income_ratio", "home_value_to_income_ratio"]].mean(axis=1)
    return out


def add_log_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for column in LOG_COLUMNS:
        if column in out.columns:
            out[f"log1p_{column}"] = compute_log1p(out[column])
    return out


def add_winsorized_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for column in WINSORIZE_COLUMNS:
        if column in out.columns:
            out[f"{column}_winsor_p01_p99"] = winsorize_series(out[column])
    return out


def add_groupwise_time_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    grouped = out.groupby("cbsa_code", group_keys=False)
    for column in LAG_COLUMNS:
        if column not in out.columns:
            continue
        out[f"{column}_lag1"] = grouped[column].shift(1)
        out[f"{column}_lag2"] = grouped[column].shift(2)
    for column in CHANGE_COLUMNS:
        if column not in out.columns:
            continue
        out[f"{column}_pct_change"] = grouped[column].pct_change(fill_method=None)
        out[f"{column}_diff"] = grouped[column].diff()
    for column in ("fertility_rate", "birth_rate", "rent_to_income_ratio", "home_value_to_income_ratio", "unemployment_rate"):
        if column not in out.columns:
            continue
        out[f"{column}_ma3"] = grouped[column].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    return out


def add_quality_flags(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["model_ready_v2_core"] = out.loc[:, [column for column in CORE_MODEL_COLUMNS if column in out.columns]].notna().all(axis=1)
    out["model_ready_v2_no_acs_fallback"] = out["model_ready_v2_core"] & out["acs_is_fallback"].eq(0)
    out["model_ready_v2_full_county_coverage"] = out["model_ready_v2_core"] & out["outcome_county_coverage_complete"].eq(1)
    out["model_ready_v2_strict"] = (
        out["model_ready_v2_core"]
        & out["acs_is_fallback"].eq(0)
        & out["outcome_county_coverage_complete"].eq(1)
        & out["fhfa_quarters"].eq(4)
        & out["laus_months"].eq(12)
    )
    return out


def build_feature_catalog(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for column in df.columns:
        if column in {"cbsa_code", "cbsa_title", "year", "acs_source", "bps_source_file", "source_coverage_notes", "qcew_area_fips"}:
            role = "excluded"
        elif column == TARGET:
            role = "target"
        elif column.startswith(f"{TARGET}_lag"):
            role = "target_history"
        elif column.startswith("model_ready_v2_"):
            role = "model_flag"
        else:
            role = "feature"
        rows.append(
            {
                "column": column,
                "role": role,
                "non_missing_count": int(df[column].notna().sum()),
                "missing_count": int(df[column].isna().sum()),
                "dtype": str(df[column].dtype),
            }
        )
    return pd.DataFrame(rows)


def write_reports(df: pd.DataFrame, feature_catalog_path: Path, coverage_path: Path, readiness_path: Path) -> None:
    feature_catalog_path.parent.mkdir(parents=True, exist_ok=True)
    build_feature_catalog(df).to_csv(feature_catalog_path, index=False)

    coverage_rows: list[dict[str, object]] = []
    for year, frame in df.groupby("year", sort=True):
        coverage_rows.append(
            {
                "year": int(year),
                "row_count": int(len(frame)),
                "model_ready_v2_core_rows": int(frame["model_ready_v2_core"].sum()),
                "model_ready_v2_no_acs_fallback_rows": int(frame["model_ready_v2_no_acs_fallback"].sum()),
                "model_ready_v2_full_county_coverage_rows": int(frame["model_ready_v2_full_county_coverage"].sum()),
                "model_ready_v2_strict_rows": int(frame["model_ready_v2_strict"].sum()),
                "fertility_rate_lag1_non_missing": int(frame["fertility_rate_lag1"].notna().sum()),
                "rent_to_income_ratio_non_missing": int(frame["rent_to_income_ratio"].notna().sum()),
                "home_value_to_income_ratio_non_missing": int(frame["home_value_to_income_ratio"].notna().sum()),
                "permit_rate_per_1000_population_non_missing": int(frame["permit_rate_per_1000_population"].notna().sum()),
                "fhfa_hpi_pct_change_non_missing": int(frame["fhfa_hpi_pct_change"].notna().sum()),
                "fmr_2br_pct_change_non_missing": int(frame["fmr_2br_pct_change"].notna().sum()),
            }
        )
    pd.DataFrame(coverage_rows).to_csv(coverage_path, index=False)

    readiness = pd.DataFrame(
        [
            {"slice": "model_ready_v2_core", "rows": int(df["model_ready_v2_core"].sum())},
            {"slice": "model_ready_v2_no_acs_fallback", "rows": int(df["model_ready_v2_no_acs_fallback"].sum())},
            {"slice": "model_ready_v2_full_county_coverage", "rows": int(df["model_ready_v2_full_county_coverage"].sum())},
            {"slice": "model_ready_v2_strict", "rows": int(df["model_ready_v2_strict"].sum())},
        ]
    )
    readiness["share_of_panel"] = readiness["rows"] / len(df)
    readiness.to_csv(readiness_path, index=False)


def build_features(
    input_path: Path,
    output_path: Path,
    feature_catalog_path: Path,
    coverage_path: Path,
    readiness_path: Path,
) -> Path:
    if not input_path.exists():
        raise FileNotFoundError(f"Processed V2 panel not found: {input_path}")
    df = pd.read_csv(input_path, dtype={"cbsa_code": str}).sort_values(KEY_COLUMNS).reset_index(drop=True)
    validate_panel(df)
    df = add_ratio_features(df)
    df = add_log_features(df)
    df = add_winsorized_features(df)
    df = add_groupwise_time_features(df)
    df = add_quality_flags(df)
    validate_panel(df)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    write_reports(df, feature_catalog_path, coverage_path, readiness_path)
    print(f"V2 feature panel: {output_path} ({len(df)} rows, {len(df.columns)} columns)")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "data" / "processed" / "us_cbsa_year_panel_v2.csv")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "data" / "processed" / "us_cbsa_year_features_v2.csv")
    parser.add_argument("--feature-catalog", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "v2_feature_catalog.csv")
    parser.add_argument("--coverage-report", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "v2_feature_coverage_by_year.csv")
    parser.add_argument("--readiness-report", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "v2_model_readiness_summary.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    build_features(
        input_path=args.input,
        output_path=args.output,
        feature_catalog_path=args.feature_catalog,
        coverage_path=args.coverage_report,
        readiness_path=args.readiness_report,
    )


if __name__ == "__main__":
    main()
