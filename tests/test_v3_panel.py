import pandas as pd

from src.v3_panel import add_lags, build_panel, build_model_ready_panel


def test_add_lags_creates_birth_next_period_and_housing_lag():
    frame = pd.DataFrame(
        [
            {"person_id": "p1", "year": 2024, "month": 1, "age": 30, "birth_event": 0, "housing_burden": 0.20, "income": 5000},
            {"person_id": "p1", "year": 2024, "month": 2, "age": 30, "birth_event": 1, "housing_burden": 0.30, "income": 5100},
            {"person_id": "p2", "year": 2024, "month": 1, "age": 35, "birth_event": 0, "housing_burden": 0.15, "income": 6000},
        ]
    )

    out = add_lags(frame)
    p1 = out.loc[out["person_id"].eq("p1")].reset_index(drop=True)
    assert pd.isna(p1.loc[1, "birth_next_period"])
    assert p1.loc[0, "birth_next_period"] == 1
    assert p1.loc[1, "housing_burden_lag1"] == 0.20
    assert p1.loc[0, "has_lag1"] == 0
    assert p1.loc[1, "has_lag1"] == 1


def test_build_model_ready_panel_flags_core_sample():
    frame = pd.DataFrame(
        [
            {"person_id": "p1", "year": 2024, "month": 1, "age": 30, "birth_event": 0, "housing_burden": 0.20, "income": 5000},
            {"person_id": "p1", "year": 2024, "month": 2, "age": 30, "birth_event": 1, "housing_burden": 0.30, "income": 5100},
        ]
    )
    out = build_model_ready_panel(frame)
    assert out["sample_ready_v3_core"].sum() == 2


def test_build_panel_writes_processed_file(tmp_path):
    cleaned_path = tmp_path / "interim" / "sipp_2024_person_month_clean.csv"
    cleaned_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {"person_id": "p1", "household_id": "h1", "year": 2024, "month": 1, "birth_event": 0, "housing_burden": 0.20, "income": 5000, "age": 30},
            {"person_id": "p1", "household_id": "h1", "year": 2024, "month": 2, "birth_event": 1, "housing_burden": 0.30, "income": 5100, "age": 30},
        ]
    ).to_csv(cleaned_path, index=False)

    output_path = tmp_path / "processed" / "us_sipp_person_month_panel_v3.csv"
    summary_path = tmp_path / "reports" / "tables" / "v3_panel_summary.csv"
    written_path, panel = build_panel(cleaned_path, output_path, summary_path)
    assert written_path == output_path
    assert output_path.exists()
    assert summary_path.exists()
    assert "birth_next_period" in panel.columns
    assert "sample_ready_v3_core" in panel.columns
