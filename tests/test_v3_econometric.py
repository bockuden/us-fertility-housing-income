import pandas as pd

from src.v3_econometric import run_v3_econometric


def test_run_v3_econometric_creates_outputs(tmp_path):
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    processed.mkdir()

    rows = []
    for person_index, person_id in enumerate(["p1", "p2", "p3"]):
        for month in range(1, 5):
            income = 3200 + person_index * 250 + month * 120
            tdebt_rent = 900 + person_index * 60 + month * 35
            thinc_rent = 2600 + person_index * 140 + month * 50
            thval_rent = 180000 + person_index * 4000 + month * 2500
            teq_rent = 45000 + person_index * 2200 + month * 1300
            rows.append(
                {
                    "person_id": person_id,
                    "household_id": f"h{person_index + 1}",
                    "year": 2024,
                    "month": month,
                    "time_key": f"2024-{month:02d}",
                    "sample_ready_v3_core": 1,
                    "sex": 2,
                    "age": 24 + person_index + (month - 1) * 0.25,
                    "income": income,
                    "birth_history": 1 if person_index > 0 else 0,
                    "birth_next_period": 1 if (person_index == 0 and month == 2) or (person_index == 2 and month == 4) else 0,
                    "tdebt_rent": tdebt_rent,
                    "thinc_rent": thinc_rent,
                    "thval_rent": thval_rent,
                    "teq_rent": teq_rent,
                    "etenure": 1 if person_index == 0 else 2,
                    "race": 1,
                    "ethnicity": 2,
                    "education": 40 + person_index,
                }
            )

    pd.DataFrame(rows).to_csv(processed / "us_sipp_person_month_panel_v3.csv", index=False)

    summary, key_coefficients = run_v3_econometric(
        input_path=processed / "us_sipp_person_month_panel_v3.csv",
        summary_path=reports / "v3_econometric_model_summary.csv",
        key_coefficients_path=reports / "v3_econometric_key_coefficients.csv",
        all_coefficients_path=reports / "v3_econometric_all_coefficients.csv",
        sample_summary_path=reports / "v3_econometric_sample_summary.csv",
        notes_path=reports / "v3_phase_d_baseline.md",
    )

    assert len(summary) == 4
    assert set(summary["model_type"]) == {"pooled_ols", "twfe"}
    assert set(summary["include_housing"]) == {0, 1}
    assert len(key_coefficients) > 0
    assert "housing_pressure" in set(key_coefficients["term"])
    assert "birth_history" in set(key_coefficients["term"])
    assert (reports / "v3_econometric_model_summary.csv").exists()
    assert (reports / "v3_econometric_key_coefficients.csv").exists()
    assert (reports / "v3_econometric_all_coefficients.csv").exists()
    assert (reports / "v3_econometric_sample_summary.csv").exists()
    assert (reports / "v3_phase_d_baseline.md").exists()


def test_run_v3_econometric_skips_twfe_without_within_person_outcome_variation(tmp_path):
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    processed.mkdir()
    frame = pd.DataFrame(
        [
            {"person_id": person, "year": 2024, "month": month, "time_key": f"2024-{month:02d}", "sample_ready_v3_core": 1, "sex": 2, "age": 30, "income": 3000, "birth_history": 1, "birth_next_period": int(person == "p1"), "tdebt_rent": 800, "thinc_rent": 2500, "thval_rent": 100000, "teq_rent": 30000, "etenure": 1, "race": 1, "ethnicity": 1, "education": 40}
            for person in ("p1", "p2") for month in (1, 2, 3)
        ]
    )
    frame.to_csv(processed / "panel.csv", index=False)

    summary, _ = run_v3_econometric(processed / "panel.csv", reports / "summary.csv", reports / "key.csv", reports / "all.csv", reports / "sample.csv", reports / "identification.csv")

    diagnostics = pd.read_csv(reports / "identification.csv")
    assert set(summary["model_type"]) == {"pooled_ols"}
    assert diagnostics.loc[0, "twfe_status"] == "not_estimable"
