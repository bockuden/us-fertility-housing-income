"""Estimate Phase F econometric baselines for the V2 metro-year panel."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import statsmodels.formula.api as smf


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TARGET = "fertility_rate"
GROUP_COLUMN = "cbsa_code"
TIME_COLUMN = "year"
SLICE_FLAGS = {
    "core": "model_ready_v2_core",
    "strict": "model_ready_v2_strict",
}
SAMPLE_SUMMARY_FLAGS = {
    "core": "model_ready_v2_core",
    "no_acs_fallback": "model_ready_v2_no_acs_fallback",
    "full_county_coverage": "model_ready_v2_full_county_coverage",
    "strict": "model_ready_v2_strict",
}
REGRESSORS = [
    "rent_to_income_ratio_winsor_p01_p99",
    "home_value_to_income_ratio_winsor_p01_p99",
    "permit_rate_per_1000_population_winsor_p01_p99",
    "unemployment_rate",
    "log1p_median_household_income",
    "log1p_qcew_employment",
]
LAG_REGRESSOR = "fertility_rate_lag1"
KEY_TERMS = [
    "rent_to_income_ratio_winsor_p01_p99",
    "home_value_to_income_ratio_winsor_p01_p99",
    "permit_rate_per_1000_population_winsor_p01_p99",
    "unemployment_rate",
    "log1p_median_household_income",
    "log1p_qcew_employment",
    "fertility_rate_lag1",
]


def load_feature_panel(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"V2 feature panel not found: {path}")
    df = pd.read_csv(path, dtype={GROUP_COLUMN: str}).sort_values([GROUP_COLUMN, TIME_COLUMN]).reset_index(drop=True)
    required = {GROUP_COLUMN, TIME_COLUMN, TARGET, *REGRESSORS, *SLICE_FLAGS.values()}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"V2 feature panel is missing columns: {sorted(missing)}")
    if df.duplicated(subset=[GROUP_COLUMN, TIME_COLUMN]).any():
        raise ValueError("V2 feature panel has duplicate cbsa-year rows")
    return df


def build_sample_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for slice_name, flag in SAMPLE_SUMMARY_FLAGS.items():
        frame = df.loc[df[flag].astype(bool)].copy()
        rows.append(
            {
                "slice_name": slice_name,
                "flag_column": flag,
                "rows": int(len(frame)),
                "unique_cbsas": int(frame[GROUP_COLUMN].nunique()),
                "unique_years": int(frame[TIME_COLUMN].nunique()),
                "min_year": int(frame[TIME_COLUMN].min()) if not frame.empty else None,
                "max_year": int(frame[TIME_COLUMN].max()) if not frame.empty else None,
                "acs_fallback_rows": int(frame["acs_is_fallback"].eq(1).sum()) if "acs_is_fallback" in frame.columns else None,
                "full_county_coverage_rows": (
                    int(frame["outcome_county_coverage_complete"].eq(1).sum())
                    if "outcome_county_coverage_complete" in frame.columns
                    else None
                ),
            }
        )
    return pd.DataFrame(rows)


def build_modeling_frame(df: pd.DataFrame, slice_flag: str, include_lag: bool) -> pd.DataFrame:
    columns = [TARGET, GROUP_COLUMN, TIME_COLUMN, *REGRESSORS]
    if include_lag:
        columns.append(LAG_REGRESSOR)
    frame = df.loc[df[slice_flag].astype(bool), columns].copy()
    frame = frame.dropna().sort_values([GROUP_COLUMN, TIME_COLUMN]).reset_index(drop=True)
    if frame.empty:
        raise ValueError(f"Modeling frame for slice `{slice_flag}` and include_lag={include_lag} is empty")
    if frame[GROUP_COLUMN].nunique() < 2:
        raise ValueError("Need at least two CBSA clusters for clustered standard errors")
    if frame[TIME_COLUMN].nunique() < 2:
        raise ValueError("Need at least two years for econometric estimation")
    return frame


def build_formula(model_type: str, include_lag: bool) -> str:
    regressors = [*REGRESSORS]
    if include_lag:
        regressors.append(LAG_REGRESSOR)
    rhs = " + ".join(regressors)
    if model_type == "twfe":
        rhs = f"{rhs} + C({GROUP_COLUMN}) + C({TIME_COLUMN})"
    return f"{TARGET} ~ {rhs}"


def fit_specification(frame: pd.DataFrame, formula: str):
    model = smf.ols(formula=formula, data=frame)
    return model.fit(cov_type="cluster", cov_kwds={"groups": frame[GROUP_COLUMN]})


def summarize_result(
    result,
    slice_name: str,
    slice_flag: str,
    model_type: str,
    include_lag: bool,
    formula: str,
    frame: pd.DataFrame,
) -> dict[str, object]:
    return {
        "spec_id": f"{slice_name}_{model_type}_{'with_lag' if include_lag else 'no_lag'}",
        "slice_name": slice_name,
        "slice_flag": slice_flag,
        "model_type": model_type,
        "include_lag": int(include_lag),
        "formula": formula,
        "rows": int(len(frame)),
        "unique_cbsas": int(frame[GROUP_COLUMN].nunique()),
        "unique_years": int(frame[TIME_COLUMN].nunique()),
        "min_year": int(frame[TIME_COLUMN].min()),
        "max_year": int(frame[TIME_COLUMN].max()),
        "target_mean": float(frame[TARGET].mean()),
        "rsquared": float(result.rsquared),
        "rsquared_adj": float(result.rsquared_adj),
        "cluster_count": int(frame[GROUP_COLUMN].nunique()),
    }


def extract_coefficients(
    result,
    spec_id: str,
    slice_name: str,
    model_type: str,
    include_lag: bool,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    all_rows: list[dict[str, object]] = []
    key_rows: list[dict[str, object]] = []
    conf_int = result.conf_int()
    for term, coefficient in result.params.items():
        row = {
            "spec_id": spec_id,
            "slice_name": slice_name,
            "model_type": model_type,
            "include_lag": int(include_lag),
            "term": term,
            "coef": float(coefficient),
            "std_err": float(result.bse[term]),
            "t_value": float(result.tvalues[term]),
            "p_value": float(result.pvalues[term]),
            "ci_low": float(conf_int.loc[term, 0]),
            "ci_high": float(conf_int.loc[term, 1]),
        }
        all_rows.append(row)
        if term in KEY_TERMS:
            key_rows.append(row)
    return all_rows, key_rows


def run_econometric(
    input_path: Path,
    summary_path: Path,
    key_coefficients_path: Path,
    all_coefficients_path: Path,
    sample_summary_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = load_feature_panel(input_path)
    spec_rows: list[dict[str, object]] = []
    key_coeff_rows: list[dict[str, object]] = []
    all_coeff_rows: list[dict[str, object]] = []

    for slice_name, slice_flag in SLICE_FLAGS.items():
        for model_type in ("pooled_ols", "twfe"):
            for include_lag in (False, True):
                frame = build_modeling_frame(df, slice_flag=slice_flag, include_lag=include_lag)
                formula = build_formula(model_type=model_type, include_lag=include_lag)
                result = fit_specification(frame, formula)
                spec_row = summarize_result(
                    result=result,
                    slice_name=slice_name,
                    slice_flag=slice_flag,
                    model_type=model_type,
                    include_lag=include_lag,
                    formula=formula,
                    frame=frame,
                )
                spec_rows.append(spec_row)
                all_rows, key_rows = extract_coefficients(
                    result=result,
                    spec_id=str(spec_row["spec_id"]),
                    slice_name=slice_name,
                    model_type=model_type,
                    include_lag=include_lag,
                )
                all_coeff_rows.extend(all_rows)
                key_coeff_rows.extend(key_rows)

    summary = pd.DataFrame(spec_rows).sort_values(["slice_name", "model_type", "include_lag"]).reset_index(drop=True)
    key_coefficients = pd.DataFrame(key_coeff_rows).sort_values(["spec_id", "term"]).reset_index(drop=True)
    all_coefficients = pd.DataFrame(all_coeff_rows).sort_values(["spec_id", "term"]).reset_index(drop=True)
    sample_summary = build_sample_summary(df)

    summary_path.parent.mkdir(parents=True, exist_ok=True)
    key_coefficients_path.parent.mkdir(parents=True, exist_ok=True)
    all_coefficients_path.parent.mkdir(parents=True, exist_ok=True)
    sample_summary_path.parent.mkdir(parents=True, exist_ok=True)

    summary.to_csv(summary_path, index=False)
    key_coefficients.to_csv(key_coefficients_path, index=False)
    all_coefficients.to_csv(all_coefficients_path, index=False)
    sample_summary.to_csv(sample_summary_path, index=False)
    print(f"V2 econometric specs: {summary_path} ({len(summary)} rows)")
    return summary, key_coefficients


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "data" / "processed" / "us_cbsa_year_features_v2.csv")
    parser.add_argument(
        "--summary",
        type=Path,
        default=PROJECT_ROOT / "reports" / "tables" / "v2_econometric_model_summary.csv",
    )
    parser.add_argument(
        "--key-coefficients",
        type=Path,
        default=PROJECT_ROOT / "reports" / "tables" / "v2_econometric_key_coefficients.csv",
    )
    parser.add_argument(
        "--all-coefficients",
        type=Path,
        default=PROJECT_ROOT / "reports" / "tables" / "v2_econometric_all_coefficients.csv",
    )
    parser.add_argument(
        "--sample-summary",
        type=Path,
        default=PROJECT_ROOT / "reports" / "tables" / "v2_econometric_sample_summary.csv",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_econometric(
        input_path=args.input,
        summary_path=args.summary,
        key_coefficients_path=args.key_coefficients,
        all_coefficients_path=args.all_coefficients,
        sample_summary_path=args.sample_summary,
    )


if __name__ == "__main__":
    main()
