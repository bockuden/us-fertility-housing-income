"""Run the V3 exploratory event-study / transition layer."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import statsmodels.api as sm

from src.v3_econometric import iterative_two_way_demean

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "processed" / "us_sipp_person_month_panel_v3.csv"
DEFAULT_SCREEN = PROJECT_ROOT / "reports" / "tables" / "v3_event_study_screen.csv"
DEFAULT_SUMMARY = PROJECT_ROOT / "reports" / "tables" / "v3_event_study_summary.csv"
DEFAULT_COEFFICIENTS = PROJECT_ROOT / "reports" / "tables" / "v3_event_study_coefficients.csv"
DEFAULT_SAMPLE = PROJECT_ROOT / "reports" / "tables" / "v3_event_study_sample.csv"
DEFAULT_NOTES = PROJECT_ROOT / "docs" / "v3_phase_e_event_study.md"

UNIT_COLUMN = "person_id"
TIME_COLUMN = "time_key"
OUTCOME_COLUMN = "birth_next_period"
EVENT_WINDOW = range(-12, 13)
OMITTED_EVENT_TIME = -1
MIN_PRE_OBS = 3
MIN_POST_OBS = 3
MIN_CONTROL_ROWS = 6
MOVE_BASELINE_CODE = 1
BURDEN_JUMP_THRESHOLD = 0.5

NUMERIC_CONTROLS = ("age", "income", "birth_history")
CATEGORICAL_CONTROLS = ("race", "ethnicity", "education")

CANDIDATES = (
    {
        "candidate_name": "mover_transition",
        "event_source": "tmover",
        "event_description": "first observation where tmover != 1",
    },
    {
        "candidate_name": "burden_jump",
        "event_source": "housing_pressure_change",
        "event_description": "first month where housing_pressure_change >= 0.5",
    },
)


def load_panel(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"V3 panel not found: {path}")
    frame = pd.read_csv(path, dtype=str)
    required = {UNIT_COLUMN, "year", "month", OUTCOME_COLUMN}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"V3 panel is missing columns: {sorted(missing)}")
    return frame


def _numeric(frame: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    out = frame.copy()
    for column in columns:
        if column in out.columns:
            out[column] = pd.to_numeric(out[column], errors="coerce")
    return out


def build_analysis_frame(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    if "sample_ready_v3_core" in out.columns:
        out = out.loc[out["sample_ready_v3_core"].astype(str).eq("1")].copy()

    out = _numeric(
        out,
        [
            "year",
            "month",
            OUTCOME_COLUMN,
            "age",
            "income",
            "birth_history",
            "tmover",
            "tdebt_rent",
            "thinc_rent",
            "race",
            "ethnicity",
            "education",
        ],
    )

    for column in ("income", "tdebt_rent", "thinc_rent"):
        if column in out.columns:
            out[column] = out[column].clip(lower=0)

    out = out.sort_values([UNIT_COLUMN, "year", "month"], kind="stable").reset_index(drop=True)
    out["age_sq"] = out["age"] ** 2 if "age" in out.columns else np.nan
    out["log1p_income"] = np.log1p(out["income"].fillna(0)) if "income" in out.columns else np.nan
    if {"tdebt_rent", "thinc_rent"}.issubset(out.columns):
        out["housing_pressure"] = np.log1p(out["tdebt_rent"].fillna(0)) - np.log1p(out["thinc_rent"].fillna(0))
        out["housing_pressure_change"] = out.groupby(UNIT_COLUMN, dropna=False)["housing_pressure"].diff()
    else:
        out["housing_pressure"] = np.nan
        out["housing_pressure_change"] = np.nan

    if TIME_COLUMN not in out.columns:
        out[TIME_COLUMN] = (
            out["year"].astype("Int64").astype(str).str.zfill(4)
            + "-"
            + out["month"].astype("Int64").astype(str).str.zfill(2)
        )

    out["move_event"] = out["tmover"].notna() & out["tmover"].ne(MOVE_BASELINE_CODE) if "tmover" in out.columns else False
    return out


def _event_flag(frame: pd.DataFrame, candidate_name: str) -> pd.Series:
    if candidate_name == "mover_transition":
        if "move_event" in frame.columns:
            return frame["move_event"].fillna(False)
        if "tmover" in frame.columns:
            return pd.to_numeric(frame["tmover"], errors="coerce").ne(MOVE_BASELINE_CODE).fillna(False)
        return pd.Series(False, index=frame.index)
    if candidate_name == "burden_jump":
        if "housing_pressure_change" in frame.columns:
            return frame["housing_pressure_change"].ge(BURDEN_JUMP_THRESHOLD).fillna(False)
        if {"tdebt_rent", "thinc_rent"}.issubset(frame.columns):
            tdebt = pd.to_numeric(frame["tdebt_rent"], errors="coerce").clip(lower=0)
            thinc = pd.to_numeric(frame["thinc_rent"], errors="coerce").clip(lower=0)
            pressure = np.log1p(tdebt.fillna(0)) - np.log1p(thinc.fillna(0))
            return pressure.groupby(frame[UNIT_COLUMN], dropna=False).diff().ge(BURDEN_JUMP_THRESHOLD).fillna(False)
        return pd.Series(False, index=frame.index)
    raise ValueError(f"Unknown candidate: {candidate_name}")


def _first_event_position(group: pd.DataFrame, event_flag: pd.Series) -> int | None:
    event_positions = np.flatnonzero(event_flag.to_numpy(dtype=bool))
    if len(event_positions) == 0:
        return None
    first_position = int(event_positions[0])
    if first_position < MIN_PRE_OBS:
        return None
    if len(group) - first_position - 1 < MIN_POST_OBS:
        return None
    return first_position


def build_candidate_sample(frame: pd.DataFrame, candidate_name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    event_flag = _event_flag(frame, candidate_name)
    rows: list[pd.DataFrame] = []
    treatment_rows: list[dict[str, object]] = []

    for person_id, group in frame.groupby(UNIT_COLUMN, sort=False):
        group = group.copy()
        group_event_flag = event_flag.loc[group.index]
        first_position = _first_event_position(group, group_event_flag)

        if first_position is None:
            if len(group) >= MIN_CONTROL_ROWS:
                group["treated"] = 0
                group["event_time"] = 0
                group["event_date"] = pd.NA
                rows.append(group)
            continue

        group["treated"] = 1
        group["event_time"] = np.arange(len(group), dtype=int) - first_position
        event_row = group.iloc[first_position]
        event_date = f"{int(event_row['year'])}-{int(event_row['month']):02d}"
        group["event_date"] = event_date
        rows.append(group)
        treatment_rows.append(
            {
                UNIT_COLUMN: person_id,
                "event_date": event_date,
                "event_time": 0,
                "event_source": candidate_name,
            }
        )

    if not rows:
        return pd.DataFrame(), pd.DataFrame(treatment_rows)

    sample = pd.concat(rows, ignore_index=True)
    treated_mask = sample["treated"].eq(1)
    sample = sample.loc[~treated_mask | sample["event_time"].between(min(EVENT_WINDOW), max(EVENT_WINDOW))].copy()
    treatment_summary = (
        pd.DataFrame(treatment_rows).sort_values([UNIT_COLUMN]).reset_index(drop=True)
        if treatment_rows
        else pd.DataFrame(columns=[UNIT_COLUMN, "event_date", "event_time", "event_source"])
    )
    return sample.reset_index(drop=True), treatment_summary


def build_design(sample: pd.DataFrame) -> tuple[pd.Series, pd.DataFrame, list[str]]:
    frame = sample.copy()

    event_terms: list[str] = []
    for event_time in EVENT_WINDOW:
        if event_time == OMITTED_EVENT_TIME:
            continue
        term = f"evt_{'m' + str(abs(event_time)) if event_time < 0 else event_time}"
        frame[term] = ((frame["treated"].eq(1)) & (frame["event_time"].eq(event_time))).astype(float)
        event_terms.append(term)

    x_parts = [frame[event_terms].astype(float)]
    for column in NUMERIC_CONTROLS:
        if column in frame.columns:
            x_parts.append(frame[[column]].astype(float))

    for column in CATEGORICAL_CONTROLS:
        if column in frame.columns:
            dummies = pd.get_dummies(
                frame[column].fillna("missing").astype(str),
                prefix=column,
                drop_first=True,
                dtype=float,
            )
            if not dummies.empty:
                x_parts.append(dummies)

    X = pd.concat(x_parts, axis=1)
    y = pd.to_numeric(frame[OUTCOME_COLUMN], errors="coerce")
    valid = y.notna() & X.notna().all(axis=1)
    frame = frame.loc[valid].copy()
    X = X.loc[valid].copy()
    y = y.loc[valid].copy()
    if frame.empty or X.empty:
        raise ValueError("Event-study design is empty after filtering")
    return y, X, event_terms


def fit_event_model(sample: pd.DataFrame) -> tuple[object, pd.DataFrame, list[str]]:
    y, X, event_terms = build_design(sample)
    analysis = sample.loc[y.index].copy()
    y_resid = iterative_two_way_demean(y.to_frame("y"), analysis, UNIT_COLUMN, TIME_COLUMN)["y"]
    x_resid = iterative_two_way_demean(X, analysis, UNIT_COLUMN, TIME_COLUMN)
    result = sm.OLS(y_resid, x_resid).fit(
        cov_type="cluster",
        cov_kwds={"groups": analysis[UNIT_COLUMN]},
    )
    fitted_sample = analysis.loc[y_resid.index].copy()
    return result, fitted_sample, event_terms


def summarize_event_terms(result, candidate_name: str, event_terms: Iterable[str]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    conf_int = result.conf_int()
    for term in event_terms:
        if term not in result.params.index:
            continue
        event_time = -int(term.removeprefix("evt_m")) if term.startswith("evt_m") else int(term.removeprefix("evt_"))
        rows.append(
            {
                "candidate_name": candidate_name,
                "term": term,
                "event_time": event_time,
                "coef": float(result.params[term]),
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


def build_screen_row(candidate_name: str, sample: pd.DataFrame, treatment_summary: pd.DataFrame, coeffs: pd.DataFrame, r2: float) -> dict[str, object]:
    pre = coeffs.loc[coeffs["is_pre_period"].eq(1)]
    post = coeffs.loc[coeffs["is_post_period"].eq(1)]
    return {
        "candidate_name": candidate_name,
        "event_source": "tmover" if candidate_name == "mover_transition" else "housing_pressure_change",
        "event_description": "first observation where tmover != 1" if candidate_name == "mover_transition" else "first month where housing_pressure_change >= 0.5",
        "treated_people": int(sample.loc[sample["treated"].eq(1), UNIT_COLUMN].nunique()),
        "control_people": int(sample.loc[sample["treated"].eq(0), UNIT_COLUMN].nunique()),
        "rows": int(len(sample)),
        "treated_rows": int(sample["treated"].eq(1).sum()),
        "control_rows": int(sample["treated"].eq(0).sum()),
        "first_event_dates": int(treatment_summary["event_date"].nunique()) if not treatment_summary.empty else 0,
        "pre_abs_mean": float(pre["coef"].abs().mean()) if not pre.empty else None,
        "post_abs_mean": float(post["coef"].abs().mean()) if not post.empty else None,
        "pre_min_p_value": float(pre["p_value"].min()) if not pre.empty else None,
        "post_min_p_value": float(post["p_value"].min()) if not post.empty else None,
        "post_mean_coef": float(post["coef"].mean()) if not post.empty else None,
        "r2": float(r2),
    }


def choose_candidate(screen: pd.DataFrame) -> str:
    if screen.empty:
        raise ValueError("Event-study screen is empty")
    ranked = screen.copy()
    ranked["treated_people_rank"] = ranked["treated_people"].fillna(0)
    ranked["pre_abs_mean_rank"] = ranked["pre_abs_mean"].fillna(np.inf)
    ranked = ranked.sort_values(
        by=["treated_people_rank", "pre_abs_mean_rank", "post_min_p_value"],
        ascending=[False, True, True],
    ).reset_index(drop=True)
    return str(ranked.loc[0, "candidate_name"])


def write_notes(output_path: Path, selected_summary: pd.DataFrame, screen: pd.DataFrame) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# V3 Phase E Event-Study / Transition Layer",
        "",
        "This note records the event-study feasibility check on the SIPP panel.",
        "",
        "## Design choice",
        "",
        "- result: not estimable with the public SIPP birth-timing fields",
        "- outcome: `birth_next_period`",
        "",
        "## Candidate screen",
        "",
    ]
    for _, row in screen.iterrows():
        pre_value = "na" if pd.isna(row["pre_abs_mean"]) else f"{float(row['pre_abs_mean']):.4f}"
        lines.append(
            f"- `{row['candidate_name']}`: treated_people={int(row['treated_people'])}, pre_abs_mean={pre_value}, rows={int(row['rows'])}"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
        "The public file releases child birth year rather than month. The derived monthly outcome is constant within each person, so a person fixed-effects event study has no identifying variation.",
        ]
    )
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_v3_event_study(
    input_path: Path,
    screen_path: Path,
    summary_path: Path,
    coefficients_path: Path,
    sample_path: Path,
    notes_path: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = load_panel(input_path)
    analysis = build_analysis_frame(raw)

    outcome_variation = analysis.groupby(UNIT_COLUMN)[OUTCOME_COLUMN].nunique(dropna=True)
    if not outcome_variation.gt(1).any():
        screen = pd.DataFrame([{
            "candidate_name": "not_estimable",
            "event_source": "public_sipp_birth_timing",
            "event_description": "Public SIPP releases child birth year, not birth month.",
            "treated_people": 0,
            "control_people": 0,
            "rows": int(len(analysis)),
            "treated_rows": 0,
            "control_rows": 0,
            "first_event_dates": 0,
            "pre_abs_mean": None,
            "post_abs_mean": None,
            "pre_min_p_value": None,
            "post_min_p_value": None,
            "post_mean_coef": None,
            "r2": None,
            "estimation_status": "not_estimable",
            "reason": "Outcome has zero within-person variation after the analytic sample filters.",
        }])
        summary = screen.assign(selected_candidate="not_estimable", selection_reason="No valid fixed-effects event-study design with this outcome.")
        empty_coefficients = pd.DataFrame(columns=["candidate_name", "term", "event_time", "coef", "std_err", "t_value", "p_value", "ci_low", "ci_high", "is_pre_period", "is_post_period"])
        screen_path.parent.mkdir(parents=True, exist_ok=True)
        screen.to_csv(screen_path, index=False)
        summary.to_csv(summary_path, index=False)
        empty_coefficients.to_csv(coefficients_path, index=False)
        pd.DataFrame(columns=["candidate_name"]).to_csv(sample_path, index=False)
        if notes_path is not None:
            write_notes(notes_path, summary, screen)
        print(f"wrote V3 event-study feasibility outputs: {screen_path}")
        return screen, summary

    screen_rows: list[dict[str, object]] = []
    coeff_tables: list[pd.DataFrame] = []
    sample_tables: list[pd.DataFrame] = []

    for spec in CANDIDATES:
        candidate_sample, treatment_summary = build_candidate_sample(analysis, str(spec["candidate_name"]))
        if candidate_sample.empty:
            screen_rows.append(
                {
                    "candidate_name": str(spec["candidate_name"]),
                    "event_source": str(spec["event_source"]),
                    "event_description": str(spec["event_description"]),
                    "treated_people": 0,
                    "control_people": 0,
                    "rows": 0,
                    "treated_rows": 0,
                    "control_rows": 0,
                    "first_event_dates": 0,
                    "pre_abs_mean": None,
                    "post_abs_mean": None,
                    "pre_min_p_value": None,
                    "post_min_p_value": None,
                    "post_mean_coef": None,
                    "r2": None,
                }
            )
            continue

        result, fitted_sample, event_terms = fit_event_model(candidate_sample)
        coeffs = summarize_event_terms(result, str(spec["candidate_name"]), event_terms)
        coeffs["candidate_name"] = str(spec["candidate_name"])
        coeff_tables.append(coeffs)
        sample_tables.append(fitted_sample.assign(candidate_name=str(spec["candidate_name"])))
        screen_rows.append(
            build_screen_row(
                candidate_name=str(spec["candidate_name"]),
                sample=fitted_sample,
                treatment_summary=treatment_summary,
                coeffs=coeffs,
                r2=float(getattr(result, "rsquared", np.nan)),
            )
        )

    screen = pd.DataFrame(screen_rows)
    if screen.empty:
        raise ValueError("Event-study screen is empty after evaluating all candidates")
    selected_candidate = choose_candidate(screen)
    selected_coeffs = pd.concat(coeff_tables, ignore_index=True)
    selected_coeffs = selected_coeffs[selected_coeffs["candidate_name"].eq(selected_candidate)].copy()
    selected_sample = pd.concat(sample_tables, ignore_index=True)
    selected_sample = selected_sample[selected_sample["candidate_name"].eq(selected_candidate)].copy()
    selected_summary = screen.loc[screen["candidate_name"].eq(selected_candidate)].copy()
    selected_summary["selected_candidate"] = selected_candidate
    selected_summary["selection_reason"] = "Selected by treated-sample coverage first, then lowest pre-trend magnitude."

    screen_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    coefficients_path.parent.mkdir(parents=True, exist_ok=True)
    sample_path.parent.mkdir(parents=True, exist_ok=True)

    screen.to_csv(screen_path, index=False)
    selected_summary.to_csv(summary_path, index=False)
    selected_coeffs.to_csv(coefficients_path, index=False)
    selected_sample.to_csv(sample_path, index=False)
    if notes_path is not None:
        write_notes(notes_path, selected_summary, screen)

    print(f"wrote V3 event-study outputs: {screen_path}")
    print(f"selected event-study candidate: {selected_candidate}")
    return screen, selected_summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--screen", type=Path, default=DEFAULT_SCREEN)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--coefficients", type=Path, default=DEFAULT_COEFFICIENTS)
    parser.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE)
    parser.add_argument("--notes", type=Path, default=DEFAULT_NOTES)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_v3_event_study(
        input_path=args.input,
        screen_path=args.screen,
        summary_path=args.summary,
        coefficients_path=args.coefficients,
        sample_path=args.sample,
        notes_path=args.notes,
    )


if __name__ == "__main__":
    main()
