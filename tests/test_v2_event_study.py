import pandas as pd

from src.v2_event_study import assign_treatment, build_balanced_window, run_event_study


def test_build_balanced_window_keeps_only_complete_core_panel():
    df = pd.DataFrame(
        [
            {"cbsa_code": "10180", "year": year, "model_ready_v2_core": True, "fertility_rate": 50.0, "unemployment_rate": 5.0, "log1p_median_household_income": 11.0, "log1p_qcew_employment": 11.0}
            for year in range(2018, 2025)
        ]
        + [
            {"cbsa_code": "19100", "year": year, "model_ready_v2_core": True, "fertility_rate": 50.0, "unemployment_rate": 5.0, "log1p_median_household_income": 11.0, "log1p_qcew_employment": 11.0}
            for year in range(2018, 2024)
        ]
    )
    out = build_balanced_window(df)
    assert out["cbsa_code"].unique().tolist() == ["10180"]


def test_assign_treatment_marks_top_quartile_as_treated():
    rows = []
    for idx, cbsa_code in enumerate(["10180", "19100", "26420", "33860"], start=1):
        for year in range(2018, 2025):
            rows.append(
                {
                    "cbsa_code": cbsa_code,
                    "year": year,
                    "rent_to_income_ratio": 0.2 + idx * 0.01 + (0.02 * idx if year == 2022 else 0.0),
                }
            )
    frame = pd.DataFrame(rows)
    sample, treatment = assign_treatment(frame, "rent_to_income_ratio", "high")
    treated = treatment.loc[treatment["treated"] == 1, "cbsa_code"].tolist()
    assert len(treated) == 1
    assert treated[0] == "33860"
    assert sample["treated"].sum() == 7


def test_run_event_study_writes_phase_g_outputs(tmp_path):
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    processed.mkdir()

    rows = []
    for cbsa_index, cbsa_code in enumerate(["10180", "19100", "26420", "33860", "41700", "47900", "12060", "16980"], start=1):
        treated = cbsa_index >= 7
        for year in range(2018, 2025):
            event_time = year - 2022
            rent_ratio = 0.20 + cbsa_index * 0.005 + (0.03 if treated and year >= 2022 else 0.0)
            fertility = 58 - 2.0 * rent_ratio + (1.0 if treated and year >= 2022 else 0.0) + event_time * 0.1
            rows.append(
                {
                    "cbsa_code": cbsa_code,
                    "year": year,
                    "fertility_rate": fertility,
                    "rent_to_income_ratio": rent_ratio,
                    "housing_cost_index": 1.5 + rent_ratio,
                    "home_value_to_income_ratio": 3.0 + cbsa_index * 0.1 + (0.4 if treated and year >= 2022 else 0.0),
                    "permit_rate_per_1000_population": 2.0 + cbsa_index * 0.1 - (0.2 if treated and year >= 2022 else 0.0),
                    "unemployment_rate": 5.0 - cbsa_index * 0.05 + event_time * 0.02,
                    "log1p_median_household_income": 11.0 + cbsa_index * 0.01 + (0.01 * (year - 2018)),
                    "log1p_qcew_employment": 11.2 + cbsa_index * 0.01 + (0.01 * (year - 2018)),
                    "model_ready_v2_core": True,
                }
            )

    pd.DataFrame(rows).to_csv(processed / "us_cbsa_year_features_v2.csv", index=False)

    screen, summary = run_event_study(
        input_path=processed / "us_cbsa_year_features_v2.csv",
        screen_path=reports / "v2_shock_screen.csv",
        summary_path=reports / "v2_event_study_summary.csv",
        coefficients_path=reports / "v2_event_study_coefficients.csv",
        sample_path=reports / "v2_event_study_sample.csv",
        selected_candidate_path=reports / "v2_event_study_treatment_sample.csv",
    )

    assert len(screen) >= 1
    assert len(summary) == 1
    assert (reports / "v2_shock_screen.csv").exists()
    assert (reports / "v2_event_study_summary.csv").exists()
    assert (reports / "v2_event_study_coefficients.csv").exists()
    assert (reports / "v2_event_study_sample.csv").exists()
    assert (reports / "v2_event_study_treatment_sample.csv").exists()
