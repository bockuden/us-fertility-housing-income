"""Screen shock candidates and run a provisional Phase G event study for V2."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import statsmodels.formula.api as smf


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GROUP_COLUMN = "cbsa_code"
TIME_COLUMN = "year"
TARGET = "fertility_rate"
EVENT_YEAR = 2022
WINDOW_START_YEAR = 2018
WINDOW_END_YEAR = 2024
TREATMENT_START_YEAR = 2019
TREATMENT_END_YEAR = 2022
SLICE_FLAG = "model_ready_v2_core"
CONTROL_COLUMNS = [
    "unemployment_rate",
    "log1p_median_household_income",
    "log1p_qcew_employment",
]
CANDIDATE_SPECS = [
    {"candidate_name": "rent_burden_surge", "variable": "rent_to_income_ratio", "direction": "high"},
    {"candidate_name": "housing_cost_surge", "variable": "housing_cost_index", "direction": "high"},
    {"candidate_name": "home_value_burden_surge", "variable": "home_value_to_income_ratio", "direction": "high"},
    {"candidate_name": "permit_supply_surge", "variable": "permit_rate_per_1000_population", "direction": "high"},
    {"candidate_name": "permit_supply_slump", "variable": "permit_rate_per_1000_population", "direction": "low"},
    {"candidate_name": "labor_market_shock", "variable": "unemployment_rate", "direction": "high"},
]


def load_feature_panel(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"V2 feature panel not found: {path}")
    df = pd.read_csv(path, dtype={GROUP_COLUMN: str}).sort_values([GROUP_COLUMN, TIME_COLUMN]).reset_index(drop=True)
    required = {GROUP_COLUMN, TIME_COLUMN, TARGET, SLICE_FLAG, *CONTROL_COLUMNS}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"V2 feature panel is missing columns: {sorted(missing)}")
    return df


def build_balanced_window(
    df: pd.DataFrame,
    slice_flag: str = SLICE_FLAG,
    start_year: int = WINDOW_START_YEAR,
    end_year: int = WINDOW_END_YEAR,
) -> pd.DataFrame:
    frame = df.loc[df[slice_flag].astype(bool) & df[TIME_COLUMN].between(start_year, end_year)].copy()
    expected_years = end_year - start_year + 1
    counts = frame.groupby(GROUP_COLUMN)[TIME_COLUMN].nunique()
    balanced_ids = counts[counts == expected_years].index
    return frame[frame[GROUP_COLUMN].isin(balanced_ids)].copy()


def assign_treatment(
    frame: pd.DataFrame,
    variable: str,
    direction: str,
    start_year: int = TREATMENT_START_YEAR,
    end_year: int = TREATMENT_END_YEAR,
    high_quantile: float = 0.75,
    low_quantile: float = 0.25,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    pivot = frame.pivot_table(index=GROUP_COLUMN, columns=TIME_COLUMN, values=variable)
    if start_year not in pivot.columns or end_year not in pivot.columns:
        raise ValueError(f"Cannot assign treatment for {variable}: missing years {start_year} or {end_year}")
    shock_change = (pivot[end_year] - pivot[start_year]).dropna().rename("shock_change")
    if shock_change.empty:
        raise ValueError(f"Cannot assign treatment for {variable}: no non-missing change values")
    if direction == "high":
        threshold = float(shock_change.quantile(high_quantile))
        treated_ids = set(shock_change[shock_change >= threshold].index)
    elif direction == "low":
        threshold = float(shock_change.quantile(low_quantile))
        treated_ids = set(shock_change[shock_change <= threshold].index)
    else:
        raise ValueError(f"Unknown treatment direction: {direction}")

    sample = frame[frame[GROUP_COLUMN].isin(shock_change.index)].copy()
    sample["treated"] = sample[GROUP_COLUMN].isin(treated_ids).astype(int)
    sample["event_time"] = sample[TIME_COLUMN] - EVENT_YEAR
    treatment_summary = pd.DataFrame(
        [
            {
                GROUP_COLUMN: cbsa_code,
                "shock_change": float(value),
                "treated": int(cbsa_code in treated_ids),
                "threshold": threshold,
                "direction": direction,
                "shock_variable": variable,
            }
            for cbsa_code, value in shock_change.items()
        ]
    ).sort_values([GROUP_COLUMN]).reset_index(drop=True)
    return sample, treatment_summary


def fit_event_study(sample: pd.DataFrame):
    frame = sample.copy()
    frame = frame[frame["event_time"] != -1].copy()
    frame["event_time_cat"] = frame["event_time"].astype(str)
    controls = " + ".join(CONTROL_COLUMNS)
    formula = (
        f"{TARGET} ~ treated:C(event_time_cat) + {controls} + "
        f"C({GROUP_COLUMN}) + C({TIME_COLUMN})"
    )
    result = smf.ols(formula=formula, data=frame).fit(
        cov_type="cluster",
        cov_kwds={"groups": frame[GROUP_COLUMN]},
    )
    return result, formula, frame


def summarize_event_terms(result, candidate_name: str, variable: str, direction: str) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    conf_int = result.conf_int()
    for term, coefficient in result.params.items():
        if not term.startswith("treated:C(event_time_cat)"):
            continue
        event_time_text = term.split("[")[-1].rstrip("]")
        event_time = int(event_time_text)
        rows.append(
            {
                "candidate_name": candidate_name,
                "shock_variable": variable,
                "direction": direction,
                "term": term,
                "event_time": event_time,
                "coef": float(coefficient),
                "std_err": float(result.bse[term]),
                "t_value": float(result.tvalues[term]),
                "p_value": float(result.pvalues[term]),
                "ci_low": float(conf_int.loc[term, 0]),
                "ci_high": float(conf_int.loc[term, 1]),
                "is_pre_period": int(event_time < 0),
                "is_post_period": int(event_time >= 0),
            }
        )
    return pd.DataFrame(rows).sort_values("event_time").reset_index(drop=True)


def build_screen_row(
    candidate_name: str,
    variable: str,
    direction: str,
    sample: pd.DataFrame,
    treatment_summary: pd.DataFrame,
    coeffs: pd.DataFrame,
) -> dict[str, object]:
    pre = coeffs.loc[coeffs["event_time"] < 0].copy()
    post = coeffs.loc[coeffs["event_time"] >= 0].copy()
    return {
        "candidate_name": candidate_name,
        "shock_variable": variable,
        "direction": direction,
        "sample_rows": int(len(sample)),
        "sample_cbsas": int(sample[GROUP_COLUMN].nunique()),
        "treated_cbsas": int(treatment_summary["treated"].sum()),
        "control_cbsas": int((treatment_summary["treated"] == 0).sum()),
        "threshold": float(treatment_summary["threshold"].iloc[0]),
        "treatment_start_year": TREATMENT_START_YEAR,
        "treatment_end_year": TREATMENT_END_YEAR,
        "event_year": EVENT_YEAR,
        "pre_abs_mean": float(pre["coef"].abs().mean()) if not pre.empty else None,
        "post_abs_mean": float(post["coef"].abs().mean()) if not post.empty else None,
        "pre_min_p_value": float(pre["p_value"].min()) if not pre.empty else None,
        "post_min_p_value": float(post["p_value"].min()) if not post.empty else None,
        "post_mean_coef": float(post["coef"].mean()) if not post.empty else None,
        "score_abs_gap": (
            abs(float(post["coef"].abs().mean()) - float(pre["coef"].abs().mean()))
            if not pre.empty and not post.empty
            else None
        ),
    }


def choose_best_candidate(screen: pd.DataFrame) -> str:
    if screen.empty:
        raise ValueError("Shock screen is empty")
    ranked = screen.sort_values(
        by=["pre_abs_mean", "post_min_p_value", "post_abs_mean"],
        ascending=[True, True, False],
    ).reset_index(drop=True)
    return str(ranked.loc[0, "candidate_name"])


def run_event_study(
    input_path: Path,
    screen_path: Path,
    summary_path: Path,
    coefficients_path: Path,
    sample_path: Path,
    selected_candidate_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = load_feature_panel(input_path)
    balanced = build_balanced_window(df)

    screen_rows: list[dict[str, object]] = []
    coefficient_tables: list[pd.DataFrame] = []
    treatment_tables: list[pd.DataFrame] = []
    fitted_frames: dict[str, pd.DataFrame] = {}
    fitted_formulas: dict[str, str] = {}

    for spec in CANDIDATE_SPECS:
        sample, treatment_summary = assign_treatment(
            balanced,
            variable=str(spec["variable"]),
            direction=str(spec["direction"]),
        )
        result, formula, fit_frame = fit_event_study(sample)
        coeffs = summarize_event_terms(
            result,
            candidate_name=str(spec["candidate_name"]),
            variable=str(spec["variable"]),
            direction=str(spec["direction"]),
        )
        coefficient_tables.append(coeffs)
        treatment_summary["candidate_name"] = str(spec["candidate_name"])
        treatment_tables.append(treatment_summary)
        fitted_frames[str(spec["candidate_name"])] = fit_frame
        fitted_formulas[str(spec["candidate_name"])] = formula
        screen_rows.append(
            build_screen_row(
                candidate_name=str(spec["candidate_name"]),
                variable=str(spec["variable"]),
                direction=str(spec["direction"]),
                sample=sample,
                treatment_summary=treatment_summary,
                coeffs=coeffs,
            )
        )

    screen = pd.DataFrame(screen_rows).sort_values(["pre_abs_mean", "post_min_p_value"]).reset_index(drop=True)
    selected_candidate = choose_best_candidate(screen)
    selected_coeffs = pd.concat(coefficient_tables, ignore_index=True)
    selected_coeffs = selected_coeffs[selected_coeffs["candidate_name"].eq(selected_candidate)].copy()
    selected_treatment = pd.concat(treatment_tables, ignore_index=True)
    selected_treatment = selected_treatment[selected_treatment["candidate_name"].eq(selected_candidate)].copy()

    summary = screen.loc[screen["candidate_name"].eq(selected_candidate)].copy()
    summary["selection_reason"] = (
        "Chosen as the lowest-pretrend candidate under the current common-event shock screen."
    )
    summary["formula"] = fitted_formulas[selected_candidate]

    screen_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    coefficients_path.parent.mkdir(parents=True, exist_ok=True)
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    selected_candidate_path.parent.mkdir(parents=True, exist_ok=True)

    screen.to_csv(screen_path, index=False)
    summary.to_csv(summary_path, index=False)
    selected_coeffs.to_csv(coefficients_path, index=False)
    fitted_frames[selected_candidate].to_csv(sample_path, index=False)
    selected_treatment.to_csv(selected_candidate_path, index=False)
    print(f"V2 shock screen: {screen_path} ({len(screen)} rows)")
    print(f"V2 selected event-study candidate: {selected_candidate}")
    return screen, summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "data" / "processed" / "us_cbsa_year_features_v2.csv")
    parser.add_argument(
        "--screen",
        type=Path,
        default=PROJECT_ROOT / "reports" / "tables" / "v2_shock_screen.csv",
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=PROJECT_ROOT / "reports" / "tables" / "v2_event_study_summary.csv",
    )
    parser.add_argument(
        "--coefficients",
        type=Path,
        default=PROJECT_ROOT / "reports" / "tables" / "v2_event_study_coefficients.csv",
    )
    parser.add_argument(
        "--sample",
        type=Path,
        default=PROJECT_ROOT / "reports" / "tables" / "v2_event_study_sample.csv",
    )
    parser.add_argument(
        "--selected-candidate",
        type=Path,
        default=PROJECT_ROOT / "reports" / "tables" / "v2_event_study_treatment_sample.csv",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_event_study(
        input_path=args.input,
        screen_path=args.screen,
        summary_path=args.summary,
        coefficients_path=args.coefficients,
        sample_path=args.sample,
        selected_candidate_path=args.selected_candidate,
    )


if __name__ == "__main__":
    main()
