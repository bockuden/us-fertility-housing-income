import pandas as pd

from src.v2_merge_data import (
    aggregate_county_outcomes,
    aggregate_hud_fmr,
    combine_acs_sources,
    run_merge,
)


def test_aggregate_county_outcomes_builds_cbsa_year_births_and_coverage():
    fertility = pd.DataFrame(
        [
            {"county_fips": "01001", "county_name": "Autauga County", "year": 2020, "births": 100},
            {"county_fips": "01003", "county_name": "Baldwin County", "year": 2020, "births": 200},
            {"county_fips": "99999", "county_name": "Unknown County", "year": 2020, "births": 50},
        ]
    )
    crosswalk = pd.DataFrame(
        [
            {"county_fips": "01001", "cbsa_code": "33860", "cbsa_title": "Montgomery, AL MSA"},
            {"county_fips": "01003", "cbsa_code": "33860", "cbsa_title": "Montgomery, AL MSA"},
            {"county_fips": "01005", "cbsa_code": "33860", "cbsa_title": "Montgomery, AL MSA"},
        ]
    )

    outcome, unmatched, ambiguous = aggregate_county_outcomes(fertility, crosswalk, 2020, 2020)

    assert len(outcome) == 1
    assert outcome.loc[0, "cbsa_code"] == "33860"
    assert outcome.loc[0, "births"] == 300
    assert outcome.loc[0, "counties_in_outcome"] == 2
    assert outcome.loc[0, "counties_in_crosswalk"] == 3
    assert round(outcome.loc[0, "county_coverage_ratio"], 4) == round(2 / 3, 4)
    assert outcome.loc[0, "outcome_county_coverage_complete"] == 0
    assert unmatched["county_fips"].tolist() == ["99999"]
    assert ambiguous.empty


def test_combine_acs_sources_keeps_primary_and_marks_fallback():
    acs_1y = pd.DataFrame(
        [
            {
                "cbsa_code": "10180",
                "year": 2021,
                "cbsa_title": "Abilene, TX Metro Area",
                "median_household_income": 60000,
                "median_gross_rent": 800,
                "median_home_value": 180000,
                "total_population": 170000,
                "female_15_44": 35000,
            }
        ]
    )
    acs_5y = pd.DataFrame(
        [
            {
                "cbsa_code": "10180",
                "year": 2020,
                "cbsa_title": "Abilene, TX Metro Area",
                "median_household_income": 59000,
                "median_gross_rent": 780,
                "median_home_value": 175000,
                "total_population": 168000,
                "female_15_44": 34500,
            },
            {
                "cbsa_code": "10180",
                "year": 2021,
                "cbsa_title": "Abilene, TX Metro Area",
                "median_household_income": 59500,
                "median_gross_rent": 790,
                "median_home_value": 178000,
                "total_population": 169000,
                "female_15_44": 34800,
            },
        ]
    )

    out = combine_acs_sources(acs_1y, acs_5y, 2020, 2021).sort_values(["cbsa_code", "year"]).reset_index(drop=True)

    assert len(out) == 2
    assert out.loc[0, "year"] == 2020
    assert out.loc[0, "acs_source"] == "acs_5y_fallback"
    assert out.loc[0, "acs_is_fallback"] == 1
    assert out.loc[1, "year"] == 2021
    assert out.loc[1, "acs_source"] == "acs_1y_primary"
    assert out.loc[1, "median_household_income"] == 60000


def test_aggregate_hud_fmr_builds_weighted_cbsa_value():
    hud = pd.DataFrame(
        [
            {
                "cbsa_code": "10180",
                "hud_area_code": "METRO10180M10180",
                "year": 2024,
                "hud_area_name": "Abilene, TX HUD Metro FMR Area",
                "fmr_2br": 900.0,
                "hud_county_rows": 2,
            },
            {
                "cbsa_code": "10180",
                "hud_area_code": "METRO10180N48001",
                "year": 2024,
                "hud_area_name": "Example Exception Area",
                "fmr_2br": 1200.0,
                "hud_county_rows": 1,
            },
        ]
    )

    out = aggregate_hud_fmr(hud, 2024, 2024)

    assert len(out) == 1
    assert out.loc[0, "cbsa_code"] == "10180"
    assert round(out.loc[0, "fmr_2br"], 4) == 1000.0
    assert out.loc[0, "hud_area_segments"] == 2
    assert out.loc[0, "hud_is_subdivided"] == 1


def test_run_merge_builds_minimal_v2_panel_and_reports(tmp_path):
    interim = tmp_path / "interim"
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    interim.mkdir()

    pd.DataFrame(
        [
            {"county_fips": "01001", "year": 2020, "county_name": "Autauga County", "births": 120},
            {"county_fips": "01003", "year": 2020, "county_name": "Baldwin County", "births": 180},
        ]
    ).to_csv(interim / "fertility_county_clean.csv", index=False)
    pd.DataFrame(
        [
            {
                "county_fips": "01001",
                "cbsa_code": "33860",
                "county_name": "Autauga County",
                "state_fips": "01",
                "state_name": "Alabama",
                "cbsa_title": "Montgomery, AL MSA",
            },
            {
                "county_fips": "01003",
                "cbsa_code": "33860",
                "county_name": "Baldwin County",
                "state_fips": "01",
                "state_name": "Alabama",
                "cbsa_title": "Montgomery, AL MSA",
            },
        ]
    ).to_csv(interim / "cbsa_crosswalk_clean.csv", index=False)
    for name in ["acs_1y_cbsa_clean.csv", "acs_5y_cbsa_clean.csv"]:
        pd.DataFrame(
            [
                {
                    "cbsa_code": "33860",
                    "year": 2020,
                    "cbsa_title": "Montgomery, AL Metro Area",
                    "median_household_income": 70000,
                    "median_gross_rent": 950,
                    "median_home_value": 220000,
                    "total_population": 400000,
                    "female_15_44": 80000,
                    "acs_dataset": "acs_acs5" if "5y" in name else "acs_acs1",
                }
            ]
        ).to_csv(interim / name, index=False)
    pd.DataFrame(
        [{"cbsa_code": "33860", "year": 2020, "cbsa_title": "Montgomery, AL", "fhfa_hpi": 250.0, "fhfa_quarters": 4}]
    ).to_csv(interim / "fhfa_hpi_metro_clean.csv", index=False)
    pd.DataFrame(
        [
            {
                "cbsa_code": "33860",
                "hud_area_code": "METRO33860M33860",
                "year": 2020,
                "hud_area_name": "Montgomery, AL HUD Metro FMR Area",
                "fmr_2br": 1000.0,
                "hud_county_rows": 2,
            }
        ]
    ).to_csv(interim / "hud_fmr_metro_clean.csv", index=False)
    pd.DataFrame(
        [
            {
                "cbsa_code": "33860",
                "year": 2020,
                "cbsa_title": "Montgomery, AL",
                "bps_total_units": 1500,
                "bps_1_unit": 1000,
                "bps_2_units": 100,
                "bps_3_4_units": 50,
                "bps_5plus_units": 350,
                "bps_5plus_structures": 20,
                "bps_source_file": "cbsaannual_202099.xls",
            }
        ]
    ).to_csv(interim / "census_bps_cbsa_clean.csv", index=False)
    pd.DataFrame(
        [{"cbsa_code": "33860", "year": 2020, "cbsa_title": "Montgomery, AL", "state_fips": "01", "unemployment_rate": 5.5, "laus_months": 12}]
    ).to_csv(interim / "bls_laus_metro_clean.csv", index=False)
    pd.DataFrame(
        [
            {
                "cbsa_code": "33860",
                "year": 2020,
                "cbsa_title": "Montgomery, AL",
                "qcew_area_fips": "C3386",
                "annual_avg_estabs": 4500,
                "annual_avg_emplvl": 100000,
                "total_annual_wages": 5000000000,
                "annual_avg_wkly_wage": 900,
                "avg_annual_pay": 47000,
            }
        ]
    ).to_csv(interim / "bls_qcew_metro_clean.csv", index=False)

    out = run_merge(interim, processed, reports, start_year=2020, end_year=2020)
    panel = pd.read_csv(out, dtype={"cbsa_code": str})

    assert len(panel) == 1
    assert panel.loc[0, "cbsa_code"] == "33860"
    assert panel.loc[0, "births"] == 300
    assert round(panel.loc[0, "fertility_rate"], 4) == 3.75
    assert round(panel.loc[0, "birth_rate"], 4) == 0.75
    assert panel.loc[0, "residential_permits_total"] == 1500
    assert (reports / "v2_merge_diagnostics.csv").exists()
    assert (reports / "v2_panel_coverage_by_year.csv").exists()
