import pandas as pd

from src.interpret import run_interpretation
from src.train import train_models


def test_run_interpretation_creates_outputs(tmp_path):
    feature_path = tmp_path / "features.csv"
    metrics_path = tmp_path / "tables" / "model_metrics.csv"
    predictions_path = tmp_path / "tables" / "model_predictions.csv"
    split_summary_path = tmp_path / "tables" / "train_split_summary.csv"
    models_dir = tmp_path / "models"
    permutation_path = tmp_path / "tables" / "permutation_importance.csv"
    ablation_metrics_path = tmp_path / "tables" / "housing_ablation_metrics.csv"
    coefficient_shift_path = tmp_path / "tables" / "income_housing_coefficient_shift.csv"
    summary_path = tmp_path / "tables" / "interpretation_summary.csv"

    rows = []
    for state_fips, state_name, base_income, housing_base in (
        ("01", "Alabama", 50000, 180000),
        ("02", "Alaska", 65000, 240000),
        ("04", "Arizona", 54000, 210000),
    ):
        for year in range(2010, 2018):
            rows.append(
                {
                    "state_fips": state_fips,
                    "state_name": state_name,
                    "year": year,
                    "fertility_rate": 70 - (year - 2010) * 0.7 + (0 if state_fips == "01" else -3 if state_fips == "02" else -1.5),
                    "fertility_rate_lag1": 70.5 - (year - 2010) * 0.7 + (0 if state_fips == "01" else -3 if state_fips == "02" else -1.5),
                    "median_household_income": base_income + (year - 2010) * 1300,
                    "median_gross_rent": 800 + (year - 2010) * 18,
                    "median_home_value": housing_base + (year - 2010) * 4500,
                    "per_capita_personal_income": 42000 + (year - 2010) * 900,
                    "unemployment_rate": 8 - (year - 2010) * 0.35,
                    "female_15_44_share": 0.2,
                    "rent_to_income_ratio": 0.22,
                    "home_value_to_income_ratio": 3.6,
                    "housing_pressure_index": 1.91,
                    "model_ready_core": True,
                }
            )
    pd.DataFrame(rows).to_csv(feature_path, index=False)

    train_models(
        input_path=feature_path,
        metrics_path=metrics_path,
        predictions_path=predictions_path,
        models_dir=models_dir,
        split_summary_path=split_summary_path,
        test_years=2,
    )

    run_interpretation(
        feature_path=feature_path,
        metrics_path=metrics_path,
        models_dir=models_dir,
        permutation_output_path=permutation_path,
        ablation_metrics_path=ablation_metrics_path,
        coefficient_shift_path=coefficient_shift_path,
        summary_path=summary_path,
        test_years=2,
    )

    assert permutation_path.exists()
    assert ablation_metrics_path.exists()
    assert coefficient_shift_path.exists()
    assert summary_path.exists()
    permutation = pd.read_csv(permutation_path)
    assert not permutation.empty
