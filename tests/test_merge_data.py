import pandas as pd

from src.merge_data import run_merge


def test_run_merge_builds_panel(tmp_path):
    interim = tmp_path / "interim"
    processed = tmp_path / "processed"
    reports = tmp_path / "reports"
    interim.mkdir()
    base = {"state_fips": "01", "state_name": "Alabama", "year": 2020}
    pd.DataFrame([{**base, "fertility_rate": 58.1, "total_population": 4800000, "female_population": 900000}]).to_csv(interim / "fertility_clean.csv", index=False)
    pd.DataFrame([{**base, "median_household_income": 50000, "median_gross_rent": 900, "median_home_value": 180000, "total_population": 4900000, "female_15_44": 900000}]).to_csv(interim / "acs_clean.csv", index=False)
    pd.DataFrame([{**base, "per_capita_personal_income": 45000}]).to_csv(interim / "bea_income_clean.csv", index=False)
    pd.DataFrame([{**base, "unemployment_rate": 5.0}]).to_csv(interim / "bls_laus_clean.csv", index=False)
    out = run_merge(interim, processed, reports)
    df = pd.read_csv(out, dtype={"state_fips": str})
    assert "rent_to_income_ratio" in df.columns
    assert "total_population" in df.columns
    assert "natality_total_population" in df.columns
    assert "source_coverage_notes" in df.columns
