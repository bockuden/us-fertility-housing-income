import pandas as pd

from src.v3_event_study import build_candidate_sample, run_v3_event_study


def _build_test_panel() -> pd.DataFrame:
    rows = []
    for person_index, person_id in enumerate(["p1", "p2", "p3", "p4"]):
        for month in range(1, 8):
            moved = person_id == "p1" and month == 4
            tmover = 2 if moved else 1
            rows.append(
                {
                    "person_id": person_id,
                    "year": 2024,
                    "month": month,
                    "time_key": f"2024-{month:02d}",
                    "sample_ready_v3_core": 1,
                    "birth_next_period": 1 if (person_id == "p1" and month >= 4) else 0,
                    "age": 26 + person_index,
                    "income": 3200 + person_index * 180 + month * 25,
                    "birth_history": 1 if person_index > 0 else 0,
                    "tmover": tmover,
                    "tdebt_rent": 900 + person_index * 40 + month * 10,
                    "thinc_rent": 2400 + person_index * 100 + month * 20,
                    "race": 1,
                    "ethnicity": 2,
                    "education": 40 + person_index,
                }
            )
    return pd.DataFrame(rows)


def test_build_candidate_sample_prefers_mover_transition():
    frame = _build_test_panel()
    sample, treatment = build_candidate_sample(frame, "mover_transition")
    assert not sample.empty
    assert treatment["person_id"].tolist() == ["p1"]
    assert sample["treated"].sum() > 0
    assert sample.loc[sample["person_id"].eq("p1"), "event_time"].tolist()[3] == 0


def test_run_v3_event_study_creates_outputs(tmp_path):
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    processed.mkdir()
    frame = _build_test_panel()
    frame.to_csv(processed / "us_sipp_person_month_panel_v3.csv", index=False)

    screen, summary = run_v3_event_study(
        input_path=processed / "us_sipp_person_month_panel_v3.csv",
        screen_path=reports / "v3_event_study_screen.csv",
        summary_path=reports / "v3_event_study_summary.csv",
        coefficients_path=reports / "v3_event_study_coefficients.csv",
        sample_path=reports / "v3_event_study_sample.csv",
        notes_path=reports / "v3_phase_e_event_study.md",
    )

    assert len(screen) >= 1
    assert len(summary) == 1
    assert (reports / "v3_event_study_screen.csv").exists()
    assert (reports / "v3_event_study_summary.csv").exists()
    assert (reports / "v3_event_study_coefficients.csv").exists()
    assert (reports / "v3_event_study_sample.csv").exists()
    assert (reports / "v3_phase_e_event_study.md").exists()


def test_run_v3_event_study_marks_constant_person_outcome_not_estimable(tmp_path):
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    processed.mkdir()
    frame = _build_test_panel()
    frame["birth_next_period"] = frame["person_id"].eq("p1").astype(int)
    frame.to_csv(processed / "panel.csv", index=False)

    screen, summary = run_v3_event_study(processed / "panel.csv", reports / "screen.csv", reports / "summary.csv", reports / "coefficients.csv", reports / "sample.csv")

    assert screen.loc[0, "estimation_status"] == "not_estimable"
    assert summary.loc[0, "selected_candidate"] == "not_estimable"
