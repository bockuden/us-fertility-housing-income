import pandas as pd

from src.v2_features import build_features


def test_build_v2_features_creates_ratios_lags_and_flags(tmp_path):
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    processed.mkdir()

    pd.DataFrame(
        [
            {
                "cbsa_code": "10180",
                "year": 2020,
                "cbsa_title": "Abilene, TX MSA",
                "births": 1800,
                "counties_in_outcome": 1,
                "counties_in_crosswalk": 1,
                "county_coverage_ratio": 1.0,
                "outcome_county_coverage_complete": 1,
                "median_household_income": 60000,
                "median_gross_rent": 1000,
                "median_home_value": 240000,
                "total_population": 200000,
                "female_15_44": 40000,
                "acs_source": "acs_5y_fallback",
                "acs_is_fallback": 1,
                "fertility_rate": 45.0,
                "birth_rate": 9.0,
                "fhfa_hpi": 200.0,
                "fhfa_quarters": 4,
                "hud_counties_covered": 1,
                "hud_area_segments": 1,
                "fmr_2br": 1100.0,
                "hud_is_subdivided": 0,
                "residential_permits_total": 500.0,
                "residential_permits_1_unit": 300.0,
                "residential_permits_2_units": 50.0,
                "residential_permits_3_4_units": 50.0,
                "residential_permits_5plus_units": 100.0,
                "residential_permits_5plus_structures": 10.0,
                "bps_source_file": "bps_2020.csv",
                "unemployment_rate": 5.0,
                "laus_months": 12,
                "qcew_area_fips": "C1018",
                "qcew_establishments": 4000.0,
                "qcew_employment": 70000.0,
                "qcew_total_annual_wages": 3500000000.0,
                "qcew_average_weekly_wage": 1000.0,
                "qcew_average_annual_pay": 52000.0,
                "source_coverage_notes": "acs_5y_fallback",
            },
            {
                "cbsa_code": "10180",
                "year": 2021,
                "cbsa_title": "Abilene, TX MSA",
                "births": 2000,
                "counties_in_outcome": 1,
                "counties_in_crosswalk": 1,
                "county_coverage_ratio": 1.0,
                "outcome_county_coverage_complete": 1,
                "median_household_income": 66000,
                "median_gross_rent": 1100,
                "median_home_value": 264000,
                "total_population": 210000,
                "female_15_44": 42000,
                "acs_source": "acs_1y_primary",
                "acs_is_fallback": 0,
                "fertility_rate": 47.619,
                "birth_rate": 9.524,
                "fhfa_hpi": 220.0,
                "fhfa_quarters": 4,
                "hud_counties_covered": 1,
                "hud_area_segments": 1,
                "fmr_2br": 1200.0,
                "hud_is_subdivided": 0,
                "residential_permits_total": 630.0,
                "residential_permits_1_unit": 330.0,
                "residential_permits_2_units": 100.0,
                "residential_permits_3_4_units": 50.0,
                "residential_permits_5plus_units": 150.0,
                "residential_permits_5plus_structures": 12.0,
                "bps_source_file": "bps_2021.csv",
                "unemployment_rate": 4.5,
                "laus_months": 12,
                "qcew_area_fips": "C1018",
                "qcew_establishments": 4200.0,
                "qcew_employment": 73000.0,
                "qcew_total_annual_wages": 3900000000.0,
                "qcew_average_weekly_wage": 1027.0,
                "qcew_average_annual_pay": 55000.0,
                "source_coverage_notes": "complete",
            },
        ]
    ).to_csv(processed / "us_cbsa_year_panel_v2.csv", index=False)

    out = build_features(
        input_path=processed / "us_cbsa_year_panel_v2.csv",
        output_path=processed / "us_cbsa_year_features_v2.csv",
        feature_catalog_path=reports / "v2_feature_catalog.csv",
        coverage_path=reports / "v2_feature_coverage_by_year.csv",
        readiness_path=reports / "v2_model_readiness_summary.csv",
    )
    df = pd.read_csv(out, dtype={"cbsa_code": str})

    row_2021 = df.loc[df["year"] == 2021].iloc[0]
    assert round(row_2021["rent_to_income_ratio"], 6) == 0.2
    assert round(row_2021["home_value_to_income_ratio"], 6) == 4.0
    assert round(row_2021["permit_rate_per_1000_population"], 6) == 3.0
    assert round(row_2021["multifamily_permit_share"], 6) == round(300.0 / 630.0, 6)
    assert row_2021["fertility_rate_lag1"] == 45.0
    assert row_2021["median_household_income_lag1"] == 60000
    assert round(row_2021["fhfa_hpi_pct_change"], 6) == 0.1
    assert row_2021["model_ready_v2_core"]
    assert row_2021["model_ready_v2_no_acs_fallback"]
    assert row_2021["model_ready_v2_full_county_coverage"]
    assert row_2021["model_ready_v2_strict"]

    row_2020 = df.loc[df["year"] == 2020].iloc[0]
    assert row_2020["model_ready_v2_core"]
    assert not row_2020["model_ready_v2_no_acs_fallback"]
    assert row_2020["log1p_births"] > 0
    assert (reports / "v2_feature_catalog.csv").exists()
    assert (reports / "v2_feature_coverage_by_year.csv").exists()
    assert (reports / "v2_model_readiness_summary.csv").exists()


def test_build_v2_features_marks_strict_false_when_quality_flags_fail(tmp_path):
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    processed.mkdir()

    pd.DataFrame(
        [
            {
                "cbsa_code": "33860",
                "year": 2023,
                "cbsa_title": "Montgomery, AL MSA",
                "births": 1500,
                "counties_in_outcome": 1,
                "counties_in_crosswalk": 2,
                "county_coverage_ratio": 0.5,
                "outcome_county_coverage_complete": 0,
                "median_household_income": 70000,
                "median_gross_rent": 1200,
                "median_home_value": 250000,
                "total_population": 300000,
                "female_15_44": 60000,
                "acs_source": "acs_1y_primary",
                "acs_is_fallback": 0,
                "fertility_rate": 25.0,
                "birth_rate": 5.0,
                "fhfa_hpi": 250.0,
                "fhfa_quarters": 3,
                "hud_counties_covered": 2,
                "hud_area_segments": 2,
                "fmr_2br": 1300.0,
                "hud_is_subdivided": 1,
                "residential_permits_total": 900.0,
                "residential_permits_1_unit": 400.0,
                "residential_permits_2_units": 100.0,
                "residential_permits_3_4_units": 100.0,
                "residential_permits_5plus_units": 300.0,
                "residential_permits_5plus_structures": 15.0,
                "bps_source_file": "bps_2023.csv",
                "unemployment_rate": 4.0,
                "laus_months": 10,
                "qcew_area_fips": "C3386",
                "qcew_establishments": 5000.0,
                "qcew_employment": 90000.0,
                "qcew_total_annual_wages": 5000000000.0,
                "qcew_average_weekly_wage": 1100.0,
                "qcew_average_annual_pay": 57000.0,
                "source_coverage_notes": "partial_county_coverage",
            }
        ]
    ).to_csv(processed / "us_cbsa_year_panel_v2.csv", index=False)

    out = build_features(
        input_path=processed / "us_cbsa_year_panel_v2.csv",
        output_path=processed / "us_cbsa_year_features_v2.csv",
        feature_catalog_path=reports / "v2_feature_catalog.csv",
        coverage_path=reports / "v2_feature_coverage_by_year.csv",
        readiness_path=reports / "v2_model_readiness_summary.csv",
    )
    df = pd.read_csv(out, dtype={"cbsa_code": str})
    row = df.iloc[0]

    assert row["model_ready_v2_core"]
    assert row["model_ready_v2_no_acs_fallback"]
    assert not row["model_ready_v2_full_county_coverage"]
    assert not row["model_ready_v2_strict"]
