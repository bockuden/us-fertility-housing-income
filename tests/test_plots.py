import pandas as pd

from src.plots import run_plots


def test_run_plots_creates_outputs(tmp_path):
    input_path = tmp_path / "panel.csv"
    figures_dir = tmp_path / "figures"
    tables_dir = tmp_path / "tables"
    df = pd.DataFrame(
        [
            {
                "state_fips": "01",
                "state_name": "Alabama",
                "year": 2010,
                "birth_count": 100,
                "fertility_rate": 60.0,
                "median_household_income": 50000,
                "median_gross_rent": 900,
                "median_home_value": 180000,
                "per_capita_personal_income": 42000,
                "unemployment_rate": 6.0,
                "rent_to_income_ratio": 0.216,
                "home_value_to_income_ratio": 3.6,
                "housing_pressure_index": 1.908,
                "model_ready_core": True,
            },
            {
                "state_fips": "01",
                "state_name": "Alabama",
                "year": 2011,
                "birth_count": 95,
                "fertility_rate": 59.0,
                "median_household_income": 51000,
                "median_gross_rent": 930,
                "median_home_value": 190000,
                "per_capita_personal_income": 43000,
                "unemployment_rate": 5.5,
                "rent_to_income_ratio": 0.219,
                "home_value_to_income_ratio": 3.725,
                "housing_pressure_index": 1.972,
                "model_ready_core": True,
            },
        ]
    )
    df.to_csv(input_path, index=False)

    run_plots(input_path, figures_dir, tables_dir)

    assert (figures_dir / "fertility_trends.png").exists()
    assert (figures_dir / "housing_affordability_trends.png").exists()
    assert (figures_dir / "correlation_heatmap.png").exists()
    assert (tables_dir / "missingness_summary.csv").exists()
    assert (tables_dir / "coverage_summary.csv").exists()
    assert (tables_dir / "state_outliers.csv").exists()
