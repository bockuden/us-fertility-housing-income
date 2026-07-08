"""Generate EDA plots and summary tables for the USA state-year panel."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
import pandas as pd
import seaborn as sns

matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PANEL_PATH = PROJECT_ROOT / "data" / "processed" / "us_state_year_panel.csv"
FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"
TABLES_DIR = PROJECT_ROOT / "reports" / "tables"


def load_panel(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Processed panel not found: {path}")
    df = pd.read_csv(path, dtype={"state_fips": str})
    required = {"state_fips", "state_name", "year", "fertility_rate"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Processed panel is missing columns: {sorted(missing)}")
    return df.sort_values(["state_fips", "year"]).reset_index(drop=True)


def ensure_dirs(figures_dir: Path, tables_dir: Path) -> None:
    figures_dir.mkdir(parents=True, exist_ok=True)
    tables_dir.mkdir(parents=True, exist_ok=True)


def build_missingness_summary(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "column": column,
                "missing_count": int(df[column].isna().sum()),
                "non_missing_count": int(df[column].notna().sum()),
                "missing_share": float(df[column].isna().mean()),
            }
            for column in df.columns
        ]
    ).sort_values(["missing_share", "column"], ascending=[False, True])


def build_coverage_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year, frame in df.groupby("year", sort=True):
        row = {"year": int(year), "row_count": int(len(frame))}
        for column in [
            "fertility_rate",
            "median_household_income",
            "median_gross_rent",
            "median_home_value",
            "per_capita_personal_income",
            "unemployment_rate",
        ]:
            row[f"{column}_non_missing"] = int(frame[column].notna().sum()) if column in frame.columns else 0
        rows.append(row)
    return pd.DataFrame(rows)


def build_outlier_table(df: pd.DataFrame) -> pd.DataFrame:
    model_ready = df[df["model_ready_core"].fillna(False)].copy() if "model_ready_core" in df.columns else df.copy()
    if model_ready.empty:
        return pd.DataFrame(columns=["state_fips", "state_name", "mean_fertility_rate", "mean_housing_pressure_index", "mean_unemployment_rate"])
    summary = (
        model_ready.groupby(["state_fips", "state_name"], as_index=False)
        .agg(
            mean_fertility_rate=("fertility_rate", "mean"),
            mean_housing_pressure_index=("housing_pressure_index", "mean"),
            mean_unemployment_rate=("unemployment_rate", "mean"),
        )
        .sort_values(["mean_housing_pressure_index", "mean_fertility_rate"], ascending=[False, True])
    )
    return pd.concat([summary.head(10), summary.tail(10)], ignore_index=True).drop_duplicates(subset=["state_fips"])


def plot_fertility_trends(df: pd.DataFrame, output_path: Path) -> None:
    fertility = df.dropna(subset=["fertility_rate"]).copy()
    if fertility.empty:
        return
    national = fertility.groupby("year", as_index=False).agg(
        mean_fertility_rate=("fertility_rate", "mean"),
        total_births=("birth_count", "sum"),
    )
    top_states = fertility[fertility["year"].eq(fertility["year"].max())].nlargest(5, "birth_count")["state_name"].tolist()
    state_lines = fertility[fertility["state_name"].isin(top_states)]

    fig, axes = plt.subplots(2, 1, figsize=(12, 9), sharex=True)
    sns.lineplot(data=national, x="year", y="mean_fertility_rate", marker="o", ax=axes[0], color="#006d77")
    axes[0].set_title("Average State Fertility Rate by Year")
    axes[0].set_ylabel("Fertility Rate")
    axes[0].grid(alpha=0.25)

    sns.lineplot(data=state_lines, x="year", y="fertility_rate", hue="state_name", ax=axes[1], linewidth=2)
    axes[1].set_title("Fertility Trends in the Largest-Birth States")
    axes[1].set_ylabel("Fertility Rate")
    axes[1].set_xlabel("Year")
    axes[1].grid(alpha=0.25)
    axes[1].legend(title="State", ncol=3, fontsize=8)

    fig.tight_layout()
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_housing_affordability_trends(df: pd.DataFrame, output_path: Path) -> None:
    subset = df.dropna(subset=["rent_to_income_ratio", "home_value_to_income_ratio"]).copy()
    if subset.empty:
        return
    national = subset.groupby("year", as_index=False).agg(
        rent_to_income_ratio=("rent_to_income_ratio", "median"),
        home_value_to_income_ratio=("home_value_to_income_ratio", "median"),
        housing_pressure_index=("housing_pressure_index", "median"),
    )
    fig, ax = plt.subplots(figsize=(12, 6))
    for column, label, color in (
        ("rent_to_income_ratio", "Rent to Income", "#e76f51"),
        ("home_value_to_income_ratio", "Home Value to Income", "#1d3557"),
        ("housing_pressure_index", "Housing Pressure Index", "#2a9d8f"),
    ):
        sns.lineplot(data=national, x="year", y=column, marker="o", ax=ax, label=label, color=color)
    ax.set_title("National Housing Affordability Trends")
    ax.set_ylabel("Ratio")
    ax.set_xlabel("Year")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_correlation_heatmap(df: pd.DataFrame, output_path: Path) -> None:
    subset = df[df["model_ready_core"].fillna(False)].copy() if "model_ready_core" in df.columns else df.copy()
    columns = [
        "fertility_rate",
        "median_household_income",
        "per_capita_personal_income",
        "median_gross_rent",
        "median_home_value",
        "unemployment_rate",
        "rent_to_income_ratio",
        "home_value_to_income_ratio",
        "housing_pressure_index",
    ]
    available = [column for column in columns if column in subset.columns]
    corr = subset[available].corr(numeric_only=True)
    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", center=0, ax=ax, linewidths=0.5)
    ax.set_title("Correlation Heatmap on Model-Ready Rows")
    fig.tight_layout()
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def run_plots(input_path: Path, figures_dir: Path, tables_dir: Path) -> None:
    sns.set_theme(style="whitegrid", context="talk")
    ensure_dirs(figures_dir, tables_dir)
    df = load_panel(input_path)

    if "housing_pressure_index" not in df.columns and {"rent_to_income_ratio", "home_value_to_income_ratio"}.issubset(df.columns):
        df["housing_pressure_index"] = df[["rent_to_income_ratio", "home_value_to_income_ratio"]].mean(axis=1)
    if "model_ready_core" not in df.columns:
        core = [column for column in ["fertility_rate", "median_household_income", "median_gross_rent", "median_home_value", "per_capita_personal_income", "unemployment_rate"] if column in df.columns]
        df["model_ready_core"] = df[core].notna().all(axis=1)

    build_missingness_summary(df).to_csv(tables_dir / "missingness_summary.csv", index=False)
    build_coverage_summary(df).to_csv(tables_dir / "coverage_summary.csv", index=False)
    build_outlier_table(df).to_csv(tables_dir / "state_outliers.csv", index=False)

    plot_fertility_trends(df, figures_dir / "fertility_trends.png")
    plot_housing_affordability_trends(df, figures_dir / "housing_affordability_trends.png")
    plot_correlation_heatmap(df, figures_dir / "correlation_heatmap.png")
    print(f"eda outputs: {figures_dir} and {tables_dir}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PANEL_PATH)
    parser.add_argument("--figures-dir", type=Path, default=FIGURES_DIR)
    parser.add_argument("--tables-dir", type=Path, default=TABLES_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_plots(args.input, args.figures_dir, args.tables_dir)


if __name__ == "__main__":
    main()
