import pandas as pd

from src.features import build_features


def test_build_features_adds_lags(tmp_path):
    panel = tmp_path / "panel.csv"
    catalog = tmp_path / "catalog.csv"
    pd.DataFrame([
        {"state_fips": "01", "state_name": "Alabama", "year": 2020, "fertility_rate": 58.0, "median_household_income": 50000, "median_gross_rent": 900, "median_home_value": 180000, "unemployment_rate": 5.0},
        {"state_fips": "01", "state_name": "Alabama", "year": 2021, "fertility_rate": 57.0, "median_household_income": 52000, "median_gross_rent": 930, "median_home_value": 190000, "unemployment_rate": 4.5},
    ]).to_csv(panel, index=False)
    build_features(panel, panel, catalog)
    df = pd.read_csv(panel, dtype={"state_fips": str})
    assert "fertility_rate_lag1" in df.columns
    assert catalog.exists()
