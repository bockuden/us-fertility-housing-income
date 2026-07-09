"""Build the V3 person-month panel and panel-ready diagnostics."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]


PERSON_ID_COLUMN = "person_id"
TIME_COLUMNS = ("year", "month")
CORE_LAG_COLUMNS = (
    "age",
    "income",
    "employment_status",
    "housing_cost",
    "housing_burden",
    "rooms",
    "bedrooms",
    "crowding",
    "move_indicator",
    "birth_event",
)


def _time_index(df: pd.DataFrame) -> pd.Series:
    if "month" in df.columns:
        return pd.to_numeric(df["year"], errors="coerce") * 100 + pd.to_numeric(df["month"], errors="coerce")
    return pd.to_numeric(df["year"], errors="coerce")


def add_lags(df: pd.DataFrame, group_col: str = PERSON_ID_COLUMN) -> pd.DataFrame:
    out = df.copy()
    sort_columns = [group_col]
    if "year" in out.columns:
        sort_columns.append("year")
    if "month" in out.columns:
        sort_columns.append("month")
    out = out.sort_values(sort_columns, kind="stable").reset_index(drop=True)
    group = out.groupby(group_col, dropna=False, sort=False)
    for column in CORE_LAG_COLUMNS:
        if column in out.columns:
            out[f"{column}_lag1"] = group[column].shift(1)
    if "birth_event" in out.columns:
        out["birth_next_period"] = group["birth_event"].shift(-1)
    else:
        out["birth_next_period"] = pd.NA
    if "housing_burden" in out.columns:
        out["housing_burden_change"] = out["housing_burden"] - out.get("housing_burden_lag1")
    if "income" in out.columns:
        out["income_change"] = out["income"] - out.get("income_lag1")
    out["has_lag1"] = 0
    lag_columns = [f"{column}_lag1" for column in CORE_LAG_COLUMNS if f"{column}_lag1" in out.columns]
    if lag_columns:
        out["has_lag1"] = out[lag_columns].notna().any(axis=1).astype(int)
    out["person_month_time_index"] = _time_index(out)
    return out


def build_model_ready_panel(df: pd.DataFrame) -> pd.DataFrame:
    out = add_lags(df)
    if "age" in out.columns:
        out["sample_age_window"] = out["age"].between(18, 44).astype(int)
    else:
        out["sample_age_window"] = 0
    if "birth_event" in out.columns:
        out["sample_birth_observed"] = out["birth_event"].notna().astype(int)
    else:
        out["sample_birth_observed"] = 0
    if "housing_burden" in out.columns:
        out["sample_housing_observed"] = out["housing_burden"].notna().astype(int)
    elif "housing_cost" in out.columns:
        out["sample_housing_observed"] = out["housing_cost"].notna().astype(int)
    elif any(column in out.columns for column in ("tdebt_rent", "thinc_rent", "thval_rent", "teq_rent")):
        housing_flags = [out[column].notna() for column in ("tdebt_rent", "thinc_rent", "thval_rent", "teq_rent") if column in out.columns]
        out["sample_housing_observed"] = pd.concat(housing_flags, axis=1).any(axis=1).astype(int) if housing_flags else 0
    else:
        out["sample_housing_observed"] = 0
    out["sample_ready_v3_core"] = (
        out["sample_age_window"].eq(1)
        & out["sample_birth_observed"].eq(1)
        & out["sample_housing_observed"].eq(1)
    ).astype(int)
    return out


def summarize_panel(df: pd.DataFrame) -> pd.DataFrame:
    summary = {
        "row_count": int(len(df)),
        "person_count": int(df[PERSON_ID_COLUMN].nunique(dropna=True)) if PERSON_ID_COLUMN in df.columns else None,
        "year_min": int(df["year"].min()) if "year" in df.columns and df["year"].notna().any() else None,
        "year_max": int(df["year"].max()) if "year" in df.columns and df["year"].notna().any() else None,
        "month_min": int(df["month"].min()) if "month" in df.columns and df["month"].notna().any() else None,
        "month_max": int(df["month"].max()) if "month" in df.columns and df["month"].notna().any() else None,
        "core_sample_rows": int(df["sample_ready_v3_core"].sum()) if "sample_ready_v3_core" in df.columns else None,
        "lagged_rows": int(df["has_lag1"].sum()) if "has_lag1" in df.columns else None,
    }
    return pd.DataFrame([summary])


def build_panel(
    cleaned_path: Path,
    output_path: Path,
    summary_path: Path | None = None,
) -> tuple[Path, pd.DataFrame]:
    if not cleaned_path.exists():
        raise FileNotFoundError(f"Cleaned SIPP file not found: {cleaned_path}")
    frame = pd.read_csv(cleaned_path, dtype=str)
    for column in ("year", "month", "age", "income", "housing_cost", "housing_burden", "rooms", "bedrooms", "crowding", "move_indicator", "birth_event"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    if PERSON_ID_COLUMN not in frame.columns:
        raise ValueError(f"Cleaned file must contain {PERSON_ID_COLUMN}")
    panel = build_model_ready_panel(frame)
    ordered_front = [
        PERSON_ID_COLUMN,
        "household_id",
        "year",
        "month",
        "person_month_id",
        "time_key",
        "panel_unit",
        "person_month_time_index",
        "birth_event",
        "birth_next_period",
        "sample_ready_v3_core",
    ]
    ordered = [column for column in ordered_front if column in panel.columns] + [column for column in panel.columns if column not in ordered_front]
    panel = panel[ordered].sort_values([PERSON_ID_COLUMN, "year", "month"], kind="stable")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    panel.to_csv(output_path, index=False)

    if summary_path is not None:
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summarize_panel(panel).to_csv(summary_path, index=False)

    return output_path, panel


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cleaned-path", type=Path, default=PROJECT_ROOT / "data" / "interim" / "sipp_2024_person_month_clean.csv")
    parser.add_argument("--output-path", type=Path, default=PROJECT_ROOT / "data" / "processed" / "us_sipp_person_month_panel_v3.csv")
    parser.add_argument("--summary-path", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "v3_panel_summary.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_path, _ = build_panel(args.cleaned_path, args.output_path, args.summary_path)
    print(f"built V3 panel: {output_path}")


if __name__ == "__main__":
    main()
