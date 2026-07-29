"""Estimate baseline econometric models for the V3 SIPP panel."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import statsmodels.api as sm

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "processed" / "us_sipp_person_month_panel_v3.csv"
DEFAULT_SUMMARY = PROJECT_ROOT / "reports" / "tables" / "v3_econometric_model_summary.csv"
DEFAULT_KEY_COEFS = PROJECT_ROOT / "reports" / "tables" / "v3_econometric_key_coefficients.csv"
DEFAULT_ALL_COEFS = PROJECT_ROOT / "reports" / "tables" / "v3_econometric_all_coefficients.csv"
DEFAULT_SAMPLE_SUMMARY = PROJECT_ROOT / "reports" / "tables" / "v3_econometric_sample_summary.csv"
DEFAULT_IDENTIFICATION = PROJECT_ROOT / "reports" / "tables" / "v3_identification_diagnostics.csv"
DEFAULT_NOTES = PROJECT_ROOT / "docs" / "v3_phase_d_baseline.md"

KEY_TERMS = {
    "age",
    "age_sq",
    "log1p_income",
    "birth_history",
    "housing_pressure",
    "housing_equity",
}
CATEGORICAL_CONTROLS = ("etenure", "race", "ethnicity", "education")
TIME_COLUMN = "time_key"
UNIT_COLUMN = "person_id"
OUTCOME_CANDIDATES = ("birth_next_period", "birth_event")


def load_panel(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"V3 panel not found: {path}")
    frame = pd.read_csv(path, dtype=str)
    required = {UNIT_COLUMN, "year", "month"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"V3 panel is missing columns: {sorted(missing)}")
    return frame


def first_present(columns: Iterable[str], frame: pd.DataFrame) -> str | None:
    for column in columns:
        if column in frame.columns:
            return column
    return None


def ensure_time_key(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    if TIME_COLUMN not in out.columns:
        out[TIME_COLUMN] = (
            pd.to_numeric(out["year"], errors="coerce").astype("Int64").astype(str).str.zfill(4)
            + "-"
            + pd.to_numeric(out["month"], errors="coerce").astype("Int64").astype(str).str.zfill(2)
        )
    return out


def to_numeric(frame: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    out = frame.copy()
    for column in columns:
        if column in out.columns:
            out[column] = pd.to_numeric(out[column], errors="coerce")
    return out


def safe_log1p(series: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    numeric = numeric.clip(lower=0)
    return np.log1p(numeric)


def build_analysis_frame(
    frame: pd.DataFrame,
    restrict_female: bool = True,
    female_code: str = "2",
    min_age: int = 18,
    max_age: int = 44,
) -> pd.DataFrame:
    out = frame.copy()
    age_column = first_present(("age", "tage", "person_age", "eage"), out)
    if age_column is None:
        raise ValueError("V3 panel needs an age column (age or tage)")
    if age_column != "age":
        out["age"] = out[age_column]

    outcome_column = first_present(OUTCOME_CANDIDATES, out)
    if outcome_column is None:
        raise ValueError("V3 panel needs a birth outcome column")
    if outcome_column != "birth_next_period":
        out["birth_next_period"] = out[outcome_column]

    out = ensure_time_key(out)
    out = to_numeric(
        out,
        (
            "year",
            "month",
            "age",
            "income",
            "birth_history",
            "tdebt_rent",
            "thinc_rent",
            "thval_rent",
            "teq_rent",
            "birth_next_period",
            "birth_event",
            "weight",
        ),
    )

    if "sample_ready_v3_core" in out.columns:
        out = out.loc[out["sample_ready_v3_core"].astype(str).eq("1")].copy()

    if restrict_female and "sex" in out.columns:
        out = out.loc[out["sex"].fillna("").astype(str).eq(female_code)].copy()

    out = out.loc[out["age"].between(min_age, max_age, inclusive="both")].copy()
    out = out.loc[out["birth_next_period"].notna()].copy()
    out = out.loc[out["person_id"].notna()].copy()

    out["age_sq"] = out["age"] ** 2
    out["log1p_income"] = safe_log1p(out["income"] if "income" in out.columns else pd.Series(0, index=out.index))
    if "birth_history" in out.columns:
        out["birth_history"] = pd.to_numeric(out["birth_history"], errors="coerce").fillna(0)
    else:
        out["birth_history"] = 0
    out["log1p_tdebt_rent"] = safe_log1p(out["tdebt_rent"] if "tdebt_rent" in out.columns else pd.Series(0, index=out.index))
    out["log1p_thinc_rent"] = safe_log1p(out["thinc_rent"] if "thinc_rent" in out.columns else pd.Series(0, index=out.index))
    out["log1p_thval_rent"] = safe_log1p(out["thval_rent"] if "thval_rent" in out.columns else pd.Series(0, index=out.index))
    out["log1p_teq_rent"] = safe_log1p(out["teq_rent"] if "teq_rent" in out.columns else pd.Series(0, index=out.index))
    out["housing_pressure"] = out["log1p_tdebt_rent"] - out["log1p_thinc_rent"]
    out["housing_equity"] = out["log1p_teq_rent"] - out["log1p_thval_rent"]
    return out.reset_index(drop=True)


def build_sample_summary(frame: pd.DataFrame) -> pd.DataFrame:
    rows = [
        {
            "sample_name": "analysis_sample",
            "rows": int(len(frame)),
            "unique_people": int(frame[UNIT_COLUMN].nunique()),
            "unique_periods": int(frame[TIME_COLUMN].nunique()) if TIME_COLUMN in frame.columns else None,
            "min_year": int(frame["year"].min()) if frame["year"].notna().any() else None,
            "max_year": int(frame["year"].max()) if frame["year"].notna().any() else None,
            "birth_event_rate": float(frame["birth_next_period"].mean()) if "birth_next_period" in frame.columns else None,
            "age_min": float(frame["age"].min()) if frame["age"].notna().any() else None,
            "age_max": float(frame["age"].max()) if frame["age"].notna().any() else None,
        }
    ]
    return pd.DataFrame(rows)


def build_identification_diagnostics(frame: pd.DataFrame) -> pd.DataFrame:
    """Record whether the outcome can support a within-person estimator."""
    outcome = pd.to_numeric(frame["birth_next_period"], errors="coerce")
    observed = frame.assign(_outcome=outcome).dropna(subset=["_outcome"])
    by_person = observed.groupby(UNIT_COLUMN, dropna=False)["_outcome"].nunique()
    people_with_variation = int(by_person.gt(1).sum())
    return pd.DataFrame(
        [
            {
                "outcome": "birth_next_period",
                "observed_rows": int(len(observed)),
                "observed_people": int(observed[UNIT_COLUMN].nunique()),
                "outcome_events": int(observed["_outcome"].sum()),
                "people_with_within_person_outcome_variation": people_with_variation,
                "twfe_status": "estimable" if people_with_variation else "not_estimable",
                "twfe_reason": "" if people_with_variation else "Outcome has zero within-person variation after the analytic sample filters.",
            }
        ]
    )


def build_design(frame: pd.DataFrame, include_housing: bool, pooled: bool) -> tuple[pd.Series, pd.DataFrame]:
    numeric_cols = ["age", "age_sq", "log1p_income", "birth_history"]
    if include_housing:
        numeric_cols.extend(["housing_pressure", "housing_equity"])

    x_parts = [frame[numeric_cols].astype(float)]
    categorical_cols = [column for column in CATEGORICAL_CONTROLS if column in frame.columns]
    for column in categorical_cols:
        dummies = pd.get_dummies(frame[column].fillna("missing").astype(str), prefix=column, drop_first=True, dtype=float)
        if not dummies.empty:
            x_parts.append(dummies)
    if pooled:
        time_dummies = pd.get_dummies(frame[TIME_COLUMN].fillna("missing").astype(str), prefix=TIME_COLUMN, drop_first=True, dtype=float)
        if not time_dummies.empty:
            x_parts.append(time_dummies)

    X = pd.concat(x_parts, axis=1)
    y = frame["birth_next_period"].astype(float)
    valid = y.notna() & X.notna().all(axis=1)
    X = X.loc[valid].copy()
    y = y.loc[valid].copy()
    if X.empty:
        raise ValueError("Model design is empty after filtering")
    return y, X


def iterative_two_way_demean(values: pd.DataFrame, frame: pd.DataFrame, unit_col: str, time_col: str, max_iter: int = 25, tol: float = 1e-10) -> pd.DataFrame:
    resid = values.astype(float).copy()
    resid = resid.fillna(0.0)
    for _ in range(max_iter):
        previous = resid.to_numpy(copy=True)
        resid = resid - resid.groupby(frame[unit_col]).transform("mean")
        resid = resid - resid.groupby(frame[time_col]).transform("mean")
        resid = resid.fillna(0.0)
        delta = np.max(np.abs(resid.to_numpy() - previous))
        if delta < tol:
            break
    return resid


def fit_ols(y: pd.Series, X: pd.DataFrame, cluster: pd.Series):
    model = sm.OLS(y, sm.add_constant(X, has_constant="add"))
    return model.fit(cov_type="cluster", cov_kwds={"groups": cluster})


def fit_twfe(y: pd.Series, X: pd.DataFrame, frame: pd.DataFrame) -> object:
    y_resid = iterative_two_way_demean(y.to_frame("y"), frame, UNIT_COLUMN, TIME_COLUMN)["y"]
    x_resid = iterative_two_way_demean(X, frame, UNIT_COLUMN, TIME_COLUMN)
    model = sm.OLS(y_resid, x_resid)
    return model.fit(cov_type="cluster", cov_kwds={"groups": frame[UNIT_COLUMN].loc[y_resid.index]})


def summarize_spec(
    result,
    spec_id: str,
    model_type: str,
    include_housing: bool,
    frame: pd.DataFrame,
    formula_note: str,
) -> dict[str, object]:
    return {
        "spec_id": spec_id,
        "model_type": model_type,
        "include_housing": int(include_housing),
        "formula_note": formula_note,
        "rows": int(len(frame)),
        "unique_people": int(frame[UNIT_COLUMN].nunique()),
        "unique_periods": int(frame[TIME_COLUMN].nunique()),
        "min_year": int(frame["year"].min()),
        "max_year": int(frame["year"].max()),
        "outcome_mean": float(frame["birth_next_period"].mean()),
        "rsquared": float(result.rsquared),
        "rsquared_adj": float(getattr(result, "rsquared_adj", np.nan)),
        "cluster_count": int(frame[UNIT_COLUMN].nunique()),
    }


def extract_coefficients(result, spec_id: str, model_type: str, include_housing: bool) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    all_rows: list[dict[str, object]] = []
    key_rows: list[dict[str, object]] = []
    conf_int = result.conf_int()
    for term, coef in result.params.items():
        row = {
            "spec_id": spec_id,
            "model_type": model_type,
            "include_housing": int(include_housing),
            "term": term,
            "coef": float(coef),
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


def build_specs(frame: pd.DataFrame, twfe_estimable: bool) -> list[tuple[str, str, bool, object, pd.DataFrame, pd.Series]]:
    specs = []
    model_specs = [
        ("pooled_ols", True),
        ("pooled_ols", False),
    ]
    if twfe_estimable:
        model_specs.extend([("twfe", True), ("twfe", False)])
    for model_type, include_housing in model_specs:
        y, X = build_design(frame, include_housing=include_housing, pooled=(model_type == "pooled_ols"))
        aligned = frame.loc[y.index].copy()
        if model_type == "pooled_ols":
            result = fit_ols(y, X, cluster=aligned[UNIT_COLUMN])
        else:
            result = fit_twfe(y, X, aligned)
        spec_id = f"{model_type}_{'full' if include_housing else 'no_housing'}"
        specs.append((spec_id, model_type, include_housing, result, aligned, y))
    return specs


def write_notes(output_path: Path, summary: pd.DataFrame, diagnostics: pd.DataFrame) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    best_twfe = summary.loc[summary["model_type"].eq("twfe") & summary["include_housing"].eq(1)].sort_values("rsquared", ascending=False).head(1)
    best_pooled = summary.loc[summary["model_type"].eq("pooled_ols") & summary["include_housing"].eq(1)].sort_values("rsquared", ascending=False).head(1)
    lines = [
        "# V3 Phase D Baseline Econometrics",
        "",
        "This note records the first baseline econometric pass on the cleaned SIPP panel.",
        "",
        "## Baseline setup",
        "",
        "- outcome: `birth_next_period`",
        "- analytic sample: female respondents age 18-44 when available in the panel",
        "- pooled model: OLS with time fixed effects",
        "- planned FE model: two-way within transformation over person and month-year",
        "- standard errors: clustered by person",
        "",
        "## Housing proxies",
        "",
        "- `housing_pressure = log1p(tdebt_rent) - log1p(thinc_rent)`",
        "- `housing_equity = log1p(teq_rent) - log1p(thval_rent)`",
        "",
        "## Best current fits",
        "",
    ]
    if not best_pooled.empty:
        row = best_pooled.iloc[0]
        lines.append(f"- best pooled spec: `{row['spec_id']}` with R2 = {row['rsquared']:.3f}")
    if not best_twfe.empty:
        row = best_twfe.iloc[0]
        lines.append(f"- best FE spec: `{row['spec_id']}` with R2 = {row['rsquared']:.3f}")
    else:
        lines.append("- FE specification: not estimable because the public SIPP outcome has no within-person variation in this sample")
    lines.extend([
        "",
        "## Interpretation guardrail",
        "",
        "The published pooled estimates are associational only. The public SIPP file releases child birth year, not month, so the derived monthly outcome cannot identify person fixed effects here.",
    ])
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_v3_econometric(
    input_path: Path,
    summary_path: Path,
    key_coefficients_path: Path,
    all_coefficients_path: Path,
    sample_summary_path: Path,
    identification_path: Path | None = None,
    notes_path: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = load_panel(input_path)
    analysis = build_analysis_frame(raw)
    sample_summary = build_sample_summary(analysis)
    diagnostics = build_identification_diagnostics(analysis)
    twfe_estimable = diagnostics.loc[0, "twfe_status"] == "estimable"

    spec_rows: list[dict[str, object]] = []
    key_rows: list[dict[str, object]] = []
    all_rows: list[dict[str, object]] = []

    for spec_id, model_type, include_housing, result, frame_used, _ in build_specs(analysis, twfe_estimable=twfe_estimable):
        spec_rows.append(
            summarize_spec(
                result=result,
                spec_id=spec_id,
                model_type=model_type,
                include_housing=include_housing,
                frame=frame_used,
                formula_note="pooled OLS with time dummies" if model_type == "pooled_ols" else "two-way within transformation on person and time",
            )
        )
        rows, key = extract_coefficients(result, spec_id, model_type, include_housing)
        all_rows.extend(rows)
        key_rows.extend(key)

    summary = pd.DataFrame(spec_rows).sort_values(["model_type", "include_housing"]).reset_index(drop=True)
    key_coefficients = pd.DataFrame(key_rows).sort_values(["spec_id", "term"]).reset_index(drop=True)
    all_coefficients = pd.DataFrame(all_rows).sort_values(["spec_id", "term"]).reset_index(drop=True)

    summary_path.parent.mkdir(parents=True, exist_ok=True)
    key_coefficients_path.parent.mkdir(parents=True, exist_ok=True)
    all_coefficients_path.parent.mkdir(parents=True, exist_ok=True)
    sample_summary_path.parent.mkdir(parents=True, exist_ok=True)
    if identification_path is not None:
        identification_path.parent.mkdir(parents=True, exist_ok=True)

    summary.to_csv(summary_path, index=False)
    key_coefficients.to_csv(key_coefficients_path, index=False)
    all_coefficients.to_csv(all_coefficients_path, index=False)
    sample_summary.to_csv(sample_summary_path, index=False)
    if identification_path is not None:
        diagnostics.to_csv(identification_path, index=False)
    if notes_path is not None:
        write_notes(notes_path, summary, diagnostics)

    print(f"wrote V3 econometric outputs: {summary_path}")
    return summary, key_coefficients


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--key-coefficients", type=Path, default=DEFAULT_KEY_COEFS)
    parser.add_argument("--all-coefficients", type=Path, default=DEFAULT_ALL_COEFS)
    parser.add_argument("--sample-summary", type=Path, default=DEFAULT_SAMPLE_SUMMARY)
    parser.add_argument("--identification", type=Path, default=DEFAULT_IDENTIFICATION)
    parser.add_argument("--notes", type=Path, default=DEFAULT_NOTES)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_v3_econometric(
        input_path=args.input,
        summary_path=args.summary,
        key_coefficients_path=args.key_coefficients,
        all_coefficients_path=args.all_coefficients,
        sample_summary_path=args.sample_summary,
        identification_path=args.identification,
        notes_path=args.notes,
    )


if __name__ == "__main__":
    main()
