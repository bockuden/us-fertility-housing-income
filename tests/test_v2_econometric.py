import pandas as pd

from src.v2_econometric import run_econometric


def test_run_v2_econometric_writes_phase_f_outputs(tmp_path):
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    processed.mkdir()

    rows = []
    for cbsa_index, cbsa_code in enumerate(["10180", "19100", "26420", "33860", "41700", "47900"], start=1):
        for year in range(2015, 2021):
            year_index = year - 2015
            income = 60000 + cbsa_index * 1500 + year_index * 800
            rent_ratio = 0.18 + 0.01 * cbsa_index + 0.002 * year_index
            home_ratio = 3.2 + 0.08 * cbsa_index + 0.03 * year_index
            permit_rate = 2.0 + 0.15 * cbsa_index + 0.05 * year_index
            unemployment = 6.5 - 0.2 * cbsa_index - 0.08 * year_index
            qcew_employment = 60000 + cbsa_index * 4000 + year_index * 1200
            fertility = (
                72
                - 18 * rent_ratio
                - 1.3 * home_ratio
                + 0.4 * permit_rate
                - 0.5 * unemployment
                + 0.00003 * income
                + 0.00002 * qcew_employment
            )
            rows.append(
                {
                    "cbsa_code": cbsa_code,
                    "year": year,
                    "fertility_rate": fertility,
                    "fertility_rate_lag1": fertility - 0.8 if year > 2015 else None,
                    "rent_to_income_ratio_winsor_p01_p99": rent_ratio,
                    "home_value_to_income_ratio_winsor_p01_p99": home_ratio,
                    "permit_rate_per_1000_population_winsor_p01_p99": permit_rate,
                    "unemployment_rate": unemployment,
                    "log1p_median_household_income": 11.0 + cbsa_index * 0.01 + year_index * 0.005,
                    "log1p_qcew_employment": 11.2 + cbsa_index * 0.015 + year_index * 0.004,
                    "acs_is_fallback": 1 if year == 2020 else 0,
                    "outcome_county_coverage_complete": 1 if cbsa_index % 2 == 0 else 0,
                    "model_ready_v2_core": True,
                    "model_ready_v2_no_acs_fallback": year != 2020,
                    "model_ready_v2_full_county_coverage": cbsa_index % 2 == 0,
                    "model_ready_v2_strict": (year != 2020) and (cbsa_index % 2 == 0),
                }
            )

    pd.DataFrame(rows).to_csv(processed / "us_cbsa_year_features_v2.csv", index=False)

    summary, key_coefficients = run_econometric(
        input_path=processed / "us_cbsa_year_features_v2.csv",
        summary_path=reports / "v2_econometric_model_summary.csv",
        key_coefficients_path=reports / "v2_econometric_key_coefficients.csv",
        all_coefficients_path=reports / "v2_econometric_all_coefficients.csv",
        sample_summary_path=reports / "v2_econometric_sample_summary.csv",
    )

    assert len(summary) == 8
    assert set(summary["model_type"]) == {"pooled_ols", "twfe"}
    assert set(summary["slice_name"]) == {"core", "strict"}
    assert set(summary["include_lag"]) == {0, 1}
    assert len(key_coefficients) > 0
    assert "rent_to_income_ratio_winsor_p01_p99" in set(key_coefficients["term"])
    assert "fertility_rate_lag1" in set(key_coefficients["term"])
    assert (reports / "v2_econometric_model_summary.csv").exists()
    assert (reports / "v2_econometric_key_coefficients.csv").exists()
    assert (reports / "v2_econometric_all_coefficients.csv").exists()
    assert (reports / "v2_econometric_sample_summary.csv").exists()
