"""Merge cleaned V2 interim CSV files into a metro-year analytical panel."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
KEY_COLUMNS = ["cbsa_code", "year"]
TARGET_START_YEAR = 2010
TARGET_END_YEAR = 2024
CORE_COVERAGE_COLUMNS = [
    "births",
    "fertility_rate",
    "median_household_income",
    "median_gross_rent",
    "median_home_value",
    "fhfa_hpi",
    "fmr_2br",
    "residential_permits_total",
    "unemployment_rate",
    "qcew_employment",
]


def validate_unique_key(df: pd.DataFrame, source: str, key_columns: list[str] | tuple[str, ...]) -> None:
    duplicated = df.duplicated(subset=list(key_columns), keep=False)
    if duplicated.any():
        examples = df.loc[duplicated, list(key_columns)].drop_duplicates().head(10).to_dict("records")
        raise ValueError(f"{source} has duplicate rows on {list(key_columns)}: {examples}")


def read_interim(path: Path, source: str, dtypes: dict[str, str]) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required V2 interim file not found: {path}")
    return pd.read_csv(path, dtype=dtypes)


def safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.mask(denominator == 0)


def prepare_unique_county_crosswalk(crosswalk: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    validate_unique_key(crosswalk, "cbsa_crosswalk", ["county_fips", "cbsa_code"])
    county_cbsa_counts = crosswalk.groupby("county_fips")["cbsa_code"].nunique()
    ambiguous_counties = county_cbsa_counts[county_cbsa_counts > 1].index
    ambiguous = crosswalk[crosswalk["county_fips"].isin(ambiguous_counties)].copy()
    unique = crosswalk[~crosswalk["county_fips"].isin(ambiguous_counties)].copy()
    unique = unique.sort_values(["county_fips", "cbsa_code"]).drop_duplicates(subset=["county_fips"], keep="first")
    validate_unique_key(unique, "cbsa_crosswalk_unique_county", ["county_fips"])
    return unique.reset_index(drop=True), ambiguous.reset_index(drop=True)


def aggregate_county_outcomes(
    fertility_county: pd.DataFrame,
    crosswalk: pd.DataFrame,
    start_year: int,
    end_year: int,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    validate_unique_key(fertility_county, "fertility_county", ["county_fips", "year"])
    unique_crosswalk, ambiguous_crosswalk = prepare_unique_county_crosswalk(crosswalk)
    county_outcome = fertility_county.loc[fertility_county["year"].between(start_year, end_year)].copy()
    merged = county_outcome.merge(
        unique_crosswalk[["county_fips", "cbsa_code", "cbsa_title"]],
        on="county_fips",
        how="left",
        validate="many_to_one",
    )
    unmatched = merged.loc[merged["cbsa_code"].isna(), ["county_fips", "county_name", "year", "births"]].copy()
    matched = merged.loc[merged["cbsa_code"].notna()].copy()
    counts_in_crosswalk = (
        unique_crosswalk.groupby("cbsa_code", as_index=False)
        .agg(
            cbsa_title=("cbsa_title", "first"),
            counties_in_crosswalk=("county_fips", "nunique"),
        )
        .sort_values("cbsa_code")
    )
    outcome = (
        matched.groupby(KEY_COLUMNS, as_index=False)
        .agg(
            cbsa_title=("cbsa_title", "first"),
            births=("births", "sum"),
            counties_in_outcome=("county_fips", "nunique"),
        )
        .sort_values(KEY_COLUMNS)
    )
    outcome = outcome.merge(counts_in_crosswalk, on=["cbsa_code", "cbsa_title"], how="left", validate="many_to_one")
    outcome["county_coverage_ratio"] = safe_divide(outcome["counties_in_outcome"], outcome["counties_in_crosswalk"])
    outcome["outcome_county_coverage_complete"] = (
        outcome["counties_in_outcome"].eq(outcome["counties_in_crosswalk"]).astype(int)
    )
    validate_unique_key(outcome, "outcome_cbsa", KEY_COLUMNS)
    return outcome, unmatched.reset_index(drop=True), ambiguous_crosswalk


def combine_acs_sources(acs_1y: pd.DataFrame, acs_5y: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    validate_unique_key(acs_1y, "acs_1y", KEY_COLUMNS)
    validate_unique_key(acs_5y, "acs_5y", KEY_COLUMNS)
    columns = [
        "cbsa_code",
        "year",
        "cbsa_title",
        "median_household_income",
        "median_gross_rent",
        "median_home_value",
        "total_population",
        "female_15_44",
    ]
    primary = acs_1y.loc[acs_1y["year"].between(start_year, end_year), columns].copy()
    primary["acs_source"] = "acs_1y_primary"
    primary["acs_is_fallback"] = 0
    primary_keys = set(zip(primary["cbsa_code"], primary["year"]))
    fallback = acs_5y.loc[acs_5y["year"].between(start_year, end_year), columns].copy()
    fallback = fallback[
        ~fallback.apply(lambda row: (row["cbsa_code"], row["year"]) in primary_keys, axis=1)
    ].copy()
    fallback["acs_source"] = "acs_5y_fallback"
    fallback["acs_is_fallback"] = 1
    combined = pd.concat([primary, fallback], ignore_index=True)
    combined = combined.sort_values(KEY_COLUMNS).reset_index(drop=True)
    validate_unique_key(combined, "acs_combined", KEY_COLUMNS)
    return combined


def aggregate_hud_fmr(hud: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    validate_unique_key(hud, "hud_fmr", ["cbsa_code", "hud_area_code", "year"])
    frame = hud.loc[hud["year"].between(start_year, end_year)].copy()
    frame["weighted_fmr_2br"] = frame["fmr_2br"] * frame["hud_county_rows"]
    aggregated = (
        frame.groupby(KEY_COLUMNS, as_index=False)
        .agg(
            weighted_fmr_2br=("weighted_fmr_2br", "sum"),
            hud_counties_covered=("hud_county_rows", "sum"),
            hud_area_segments=("hud_area_code", "nunique"),
        )
        .sort_values(KEY_COLUMNS)
    )
    aggregated["fmr_2br"] = safe_divide(aggregated["weighted_fmr_2br"], aggregated["hud_counties_covered"]).round(4)
    aggregated["hud_is_subdivided"] = aggregated["hud_area_segments"].gt(1).astype(int)
    aggregated = aggregated.drop(columns=["weighted_fmr_2br"])
    validate_unique_key(aggregated, "hud_fmr_cbsa", KEY_COLUMNS)
    return aggregated


def prepare_fhfa_hpi(fhfa: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    validate_unique_key(fhfa, "fhfa_hpi", KEY_COLUMNS)
    return fhfa.loc[fhfa["year"].between(start_year, end_year), ["cbsa_code", "year", "fhfa_hpi", "fhfa_quarters"]].copy()


def prepare_bps(bps: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    validate_unique_key(bps, "census_bps", KEY_COLUMNS)
    frame = bps.loc[bps["year"].between(start_year, end_year)].copy()
    return frame.rename(
        columns={
            "bps_total_units": "residential_permits_total",
            "bps_1_unit": "residential_permits_1_unit",
            "bps_2_units": "residential_permits_2_units",
            "bps_3_4_units": "residential_permits_3_4_units",
            "bps_5plus_units": "residential_permits_5plus_units",
            "bps_5plus_structures": "residential_permits_5plus_structures",
        }
    )[
        [
            "cbsa_code",
            "year",
            "residential_permits_total",
            "residential_permits_1_unit",
            "residential_permits_2_units",
            "residential_permits_3_4_units",
            "residential_permits_5plus_units",
            "residential_permits_5plus_structures",
            "bps_source_file",
        ]
    ].copy()


def prepare_laus(laus: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    validate_unique_key(laus, "bls_laus", KEY_COLUMNS)
    return laus.loc[laus["year"].between(start_year, end_year), ["cbsa_code", "year", "unemployment_rate", "laus_months"]].copy()


def prepare_qcew(qcew: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    validate_unique_key(qcew, "bls_qcew", KEY_COLUMNS)
    frame = qcew.loc[qcew["year"].between(start_year, end_year)].copy()
    return frame.rename(
        columns={
            "annual_avg_estabs": "qcew_establishments",
            "annual_avg_emplvl": "qcew_employment",
            "total_annual_wages": "qcew_total_annual_wages",
            "annual_avg_wkly_wage": "qcew_average_weekly_wage",
            "avg_annual_pay": "qcew_average_annual_pay",
        }
    )[
        [
            "cbsa_code",
            "year",
            "qcew_area_fips",
            "qcew_establishments",
            "qcew_employment",
            "qcew_total_annual_wages",
            "qcew_average_weekly_wage",
            "qcew_average_annual_pay",
        ]
    ].copy()


def merge_source(panel: pd.DataFrame, source: pd.DataFrame, name: str) -> pd.DataFrame:
    validate_unique_key(source, name, KEY_COLUMNS)
    features = [column for column in source.columns if column not in {"cbsa_title"} and column not in KEY_COLUMNS]
    return panel.merge(source[KEY_COLUMNS + features], on=KEY_COLUMNS, how="left", validate="one_to_one")


def add_derived_metrics(panel: pd.DataFrame) -> pd.DataFrame:
    out = panel.copy()
    out["fertility_rate"] = safe_divide(out["births"] * 1000, out["female_15_44"]).round(4)
    out["birth_rate"] = safe_divide(out["births"] * 1000, out["total_population"]).round(4)
    return out


def build_source_coverage_notes(panel: pd.DataFrame) -> pd.Series:
    notes: list[str] = []
    for _, row in panel.iterrows():
        row_notes: list[str] = []
        if pd.isna(row.get("median_household_income")):
            row_notes.append("acs_missing")
        elif row.get("acs_is_fallback") == 1:
            row_notes.append("acs_5y_fallback")
        if pd.isna(row.get("fhfa_hpi")):
            row_notes.append("fhfa_missing")
        if pd.isna(row.get("fmr_2br")):
            row_notes.append("hud_missing")
        if pd.isna(row.get("residential_permits_total")):
            row_notes.append("bps_missing")
        if pd.isna(row.get("unemployment_rate")):
            row_notes.append("laus_missing")
        if pd.isna(row.get("qcew_employment")):
            row_notes.append("qcew_missing")
        if row.get("outcome_county_coverage_complete") == 0:
            row_notes.append("partial_county_coverage")
        notes.append(";".join(row_notes) if row_notes else "complete")
    return pd.Series(notes, index=panel.index, dtype="object").fillna("complete")


def write_reports(
    panel: pd.DataFrame,
    reports_dir: Path,
    unmatched_counties: pd.DataFrame,
    ambiguous_crosswalk: pd.DataFrame,
) -> None:
    reports_dir.mkdir(parents=True, exist_ok=True)

    pd.DataFrame(
        [
            {
                "column": column,
                "missing_count": int(panel[column].isna().sum()),
                "non_missing_count": int(panel[column].notna().sum()),
            }
            for column in panel.columns
        ]
    ).to_csv(reports_dir / "v2_panel_missingness.csv", index=False)

    coverage_rows: list[dict[str, int]] = []
    for year, frame in panel.groupby("year", sort=True):
        row: dict[str, int] = {
            "year": int(year),
            "row_count": int(len(frame)),
            "acs_fallback_rows": int(frame["acs_is_fallback"].eq(1).sum()),
            "partial_county_coverage_rows": int(frame["outcome_county_coverage_complete"].eq(0).sum()),
            "hud_subdivided_rows": int(frame["hud_is_subdivided"].eq(1).sum()),
        }
        for column in CORE_COVERAGE_COLUMNS:
            row[f"{column}_non_missing"] = int(frame[column].notna().sum()) if column in frame.columns else 0
        coverage_rows.append(row)
    pd.DataFrame(coverage_rows).to_csv(reports_dir / "v2_panel_coverage_by_year.csv", index=False)

    county_coverage = (
        panel.groupby("year", as_index=False)
        .agg(
            row_count=("cbsa_code", "size"),
            mean_county_coverage_ratio=("county_coverage_ratio", "mean"),
            median_county_coverage_ratio=("county_coverage_ratio", "median"),
            full_county_coverage_rows=("outcome_county_coverage_complete", "sum"),
        )
        .sort_values("year")
    )
    county_coverage["partial_county_coverage_rows"] = (
        county_coverage["row_count"] - county_coverage["full_county_coverage_rows"]
    )
    county_coverage.to_csv(reports_dir / "v2_outcome_county_coverage_by_year.csv", index=False)

    diagnostics = pd.DataFrame(
        [
            {"metric": "panel_rows", "value": int(len(panel))},
            {"metric": "unique_cbsa", "value": int(panel["cbsa_code"].nunique())},
            {"metric": "min_year", "value": int(panel["year"].min())},
            {"metric": "max_year", "value": int(panel["year"].max())},
            {"metric": "acs_fallback_rows", "value": int(panel["acs_is_fallback"].eq(1).sum())},
            {
                "metric": "partial_county_coverage_rows",
                "value": int(panel["outcome_county_coverage_complete"].eq(0).sum()),
            },
            {"metric": "mean_county_coverage_ratio", "value": round(float(panel["county_coverage_ratio"].mean()), 6)},
            {"metric": "median_county_coverage_ratio", "value": round(float(panel["county_coverage_ratio"].median()), 6)},
            {"metric": "unmatched_outcome_county_rows", "value": int(len(unmatched_counties))},
            {"metric": "unmatched_outcome_unique_counties", "value": int(unmatched_counties["county_fips"].nunique())},
            {"metric": "ambiguous_crosswalk_counties", "value": int(ambiguous_crosswalk["county_fips"].nunique())},
            {"metric": "rows_missing_bps", "value": int(panel["residential_permits_total"].isna().sum())},
            {"metric": "rows_missing_qcew", "value": int(panel["qcew_employment"].isna().sum())},
        ]
    )
    diagnostics.to_csv(reports_dir / "v2_merge_diagnostics.csv", index=False)

    unmatched_counties.sort_values(["year", "county_fips"]).to_csv(
        reports_dir / "v2_unmatched_outcome_counties.csv",
        index=False,
    )
    ambiguous_crosswalk.sort_values(["county_fips", "cbsa_code"]).to_csv(
        reports_dir / "v2_ambiguous_crosswalk_counties.csv",
        index=False,
    )


def run_merge(
    interim_dir: Path,
    processed_dir: Path,
    reports_dir: Path,
    start_year: int = TARGET_START_YEAR,
    end_year: int = TARGET_END_YEAR,
) -> Path:
    fertility_county = read_interim(
        interim_dir / "fertility_county_clean.csv",
        "fertility_county",
        {"county_fips": str},
    )
    crosswalk = read_interim(
        interim_dir / "cbsa_crosswalk_clean.csv",
        "cbsa_crosswalk",
        {"county_fips": str, "cbsa_code": str, "state_fips": str},
    )
    acs_1y = read_interim(interim_dir / "acs_1y_cbsa_clean.csv", "acs_1y", {"cbsa_code": str})
    acs_5y = read_interim(interim_dir / "acs_5y_cbsa_clean.csv", "acs_5y", {"cbsa_code": str})
    fhfa = read_interim(interim_dir / "fhfa_hpi_metro_clean.csv", "fhfa", {"cbsa_code": str})
    hud = read_interim(interim_dir / "hud_fmr_metro_clean.csv", "hud", {"cbsa_code": str, "hud_area_code": str})
    bps = read_interim(interim_dir / "census_bps_cbsa_clean.csv", "bps", {"cbsa_code": str})
    laus = read_interim(interim_dir / "bls_laus_metro_clean.csv", "laus", {"cbsa_code": str})
    qcew = read_interim(interim_dir / "bls_qcew_metro_clean.csv", "qcew", {"cbsa_code": str, "qcew_area_fips": str})

    panel, unmatched_counties, ambiguous_crosswalk = aggregate_county_outcomes(
        fertility_county,
        crosswalk,
        start_year,
        end_year,
    )
    acs_combined = combine_acs_sources(acs_1y, acs_5y, start_year, end_year)
    hud_cbsa = aggregate_hud_fmr(hud, start_year, end_year)
    panel = merge_source(panel, acs_combined, "acs_combined")
    panel = add_derived_metrics(panel)
    panel = merge_source(panel, prepare_fhfa_hpi(fhfa, start_year, end_year), "fhfa_hpi")
    panel = merge_source(panel, hud_cbsa, "hud_fmr_cbsa")
    panel = merge_source(panel, prepare_bps(bps, start_year, end_year), "census_bps_cbsa")
    panel = merge_source(panel, prepare_laus(laus, start_year, end_year), "bls_laus")
    panel = merge_source(panel, prepare_qcew(qcew, start_year, end_year), "bls_qcew")
    panel["source_coverage_notes"] = build_source_coverage_notes(panel)
    validate_unique_key(panel, "v2_panel", KEY_COLUMNS)

    processed_dir.mkdir(parents=True, exist_ok=True)
    output = processed_dir / "us_cbsa_year_panel_v2.csv"
    panel.sort_values(KEY_COLUMNS).to_csv(output, index=False)
    write_reports(panel, reports_dir, unmatched_counties, ambiguous_crosswalk)
    print(f"merged V2 panel: {output} ({len(panel)} rows)")
    return output


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interim-dir", type=Path, default=PROJECT_ROOT / "data" / "interim")
    parser.add_argument("--processed-dir", type=Path, default=PROJECT_ROOT / "data" / "processed")
    parser.add_argument("--reports-dir", type=Path, default=PROJECT_ROOT / "reports" / "tables")
    parser.add_argument("--start-year", type=int, default=TARGET_START_YEAR)
    parser.add_argument("--end-year", type=int, default=TARGET_END_YEAR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_merge(
        interim_dir=args.interim_dir,
        processed_dir=args.processed_dir,
        reports_dir=args.reports_dir,
        start_year=args.start_year,
        end_year=args.end_year,
    )


if __name__ == "__main__":
    main()
