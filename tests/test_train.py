import pandas as pd

from src.train import train_models


def test_train_models_creates_metrics_and_predictions(tmp_path):
    input_path = tmp_path / "features.csv"
    metrics_path = tmp_path / "tables" / "model_metrics.csv"
    predictions_path = tmp_path / "tables" / "model_predictions.csv"
    split_summary_path = tmp_path / "tables" / "train_split_summary.csv"
    models_dir = tmp_path / "models"

    rows = []
    for state_fips, state_name, base_income in (("01", "Alabama", 50000), ("02", "Alaska", 65000)):
        for year in range(2010, 2016):
            rows.append(
                {
                    "state_fips": state_fips,
                    "state_name": state_name,
                    "year": year,
                    "fertility_rate": 70 - (year - 2010) * 0.8 + (0 if state_fips == "01" else -3),
                    "fertility_rate_lag1": 71 - (year - 2010) * 0.8 + (0 if state_fips == "01" else -3),
                    "median_household_income": base_income + (year - 2010) * 1200,
                    "median_gross_rent": 800 + (year - 2010) * 20,
                    "median_home_value": 180000 + (year - 2010) * 4000,
                    "per_capita_personal_income": 42000 + (year - 2010) * 900,
                    "unemployment_rate": 8 - (year - 2010) * 0.3,
                    "female_15_44_share": 0.2,
                    "rent_to_income_ratio": 0.22,
                    "home_value_to_income_ratio": 3.6,
                    "housing_pressure_index": 1.91,
                    "model_ready_core": True,
                }
            )
    pd.DataFrame(rows).to_csv(input_path, index=False)

    metrics, predictions = train_models(
        input_path=input_path,
        metrics_path=metrics_path,
        predictions_path=predictions_path,
        models_dir=models_dir,
        split_summary_path=split_summary_path,
        test_years=2,
    )

    assert {"baseline_mean", "baseline_last_value", "linear_regression", "ridge_cv", "lasso_cv", "random_forest"} <= set(metrics["model"])
    assert metrics_path.exists()
    assert predictions_path.exists()
    assert split_summary_path.exists()
    assert (models_dir / "linear_regression.joblib").exists()
    assert "baseline_last_value" in predictions.columns
