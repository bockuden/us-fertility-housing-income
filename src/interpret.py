"""Interpret trained USA models and compare housing feature ablations."""

from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LassoCV, LinearRegression, RidgeCV
from sklearn.pipeline import Pipeline

try:
    from src.train import (
        PROJECT_ROOT,
        TARGET,
        build_modeling_frame,
        build_preprocessor,
        evaluate_predictions,
        get_feature_lists,
        load_feature_panel,
        split_train_test,
    )
except ModuleNotFoundError:
    from train import (  # type: ignore
        PROJECT_ROOT,
        TARGET,
        build_modeling_frame,
        build_preprocessor,
        evaluate_predictions,
        get_feature_lists,
        load_feature_panel,
        split_train_test,
    )

HOUSING_COLUMNS = {
    "median_gross_rent",
    "median_home_value",
    "rent_to_income_ratio",
    "home_value_to_income_ratio",
    "housing_pressure_index",
}


def select_best_model(metrics_path: Path) -> str:
    metrics = pd.read_csv(metrics_path)
    candidates = metrics[~metrics["model"].str.startswith("baseline_")].copy()
    if candidates.empty:
        raise ValueError("No trained non-baseline models found in metrics table")
    return candidates.sort_values(["rmse", "mae", "model"]).iloc[0]["model"]


def load_best_estimator(models_dir: Path, metrics_path: Path):
    model_name = select_best_model(metrics_path)
    model_path = models_dir / f"{model_name}.joblib"
    if not model_path.exists():
        raise FileNotFoundError(f"Best model artifact not found: {model_path}")
    return model_name, joblib.load(model_path)


def build_test_frame(feature_path: Path, test_years: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    modeling = build_modeling_frame(load_feature_panel(feature_path))
    return split_train_test(modeling, test_years=test_years)


def run_permutation_importance(
    feature_path: Path,
    metrics_path: Path,
    models_dir: Path,
    output_path: Path,
    test_years: int,
) -> pd.DataFrame:
    train_df, test_df = build_test_frame(feature_path, test_years=test_years)
    numeric_features, categorical_features = get_feature_lists(train_df)
    features = numeric_features + categorical_features
    model_name, estimator = load_best_estimator(models_dir, metrics_path)
    X_test = test_df[features]
    y_test = test_df[TARGET]
    result = permutation_importance(
        estimator,
        X_test,
        y_test,
        n_repeats=25,
        random_state=42,
        scoring="neg_root_mean_squared_error",
    )
    importance = pd.DataFrame(
        {
            "model": model_name,
            "feature": features,
            "importance_mean": result.importances_mean,
            "importance_std": result.importances_std,
        }
    ).sort_values(["importance_mean", "feature"], ascending=[False, True]).reset_index(drop=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    importance.to_csv(output_path, index=False)
    return importance


def make_interpret_estimators(preprocessor) -> dict[str, Pipeline]:
    return {
        "linear_regression": Pipeline([("preprocessor", preprocessor), ("model", LinearRegression())]),
        "ridge_cv": Pipeline([("preprocessor", preprocessor), ("model", RidgeCV(alphas=np.logspace(-2, 3, 12)))]),
        "lasso_cv": Pipeline([("preprocessor", preprocessor), ("model", LassoCV(alphas=np.logspace(-4, 1, 12), cv=3, max_iter=20000, random_state=42))]),
    }


def extract_named_coefficients(estimator: Pipeline) -> pd.Series:
    preprocessor = estimator.named_steps["preprocessor"]
    model = estimator.named_steps["model"]
    feature_names = preprocessor.get_feature_names_out()
    return pd.Series(model.coef_, index=feature_names, dtype=float)


def run_housing_ablation(
    feature_path: Path,
    metrics_output_path: Path,
    coef_output_path: Path,
    test_years: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    train_df, test_df = build_test_frame(feature_path, test_years=test_years)
    numeric_features, categorical_features = get_feature_lists(train_df)
    scenarios = {
        "with_housing": numeric_features,
        "no_housing": [feature for feature in numeric_features if feature not in HOUSING_COLUMNS],
    }

    metrics_rows = []
    coef_rows = []

    for scenario, numeric_subset in scenarios.items():
        preprocessor = build_preprocessor(numeric_subset, categorical_features)
        estimators = make_interpret_estimators(preprocessor)
        X_train = train_df[numeric_subset + categorical_features]
        X_test = test_df[numeric_subset + categorical_features]
        y_train = train_df[TARGET]
        y_test = test_df[TARGET]

        for model_name, estimator in estimators.items():
            fitted = estimator.fit(X_train, y_train)
            predictions = fitted.predict(X_test)
            metrics_rows.append(
                {
                    "scenario": scenario,
                    "model": model_name,
                    **evaluate_predictions(y_test, predictions),
                    "feature_count_numeric": int(len(numeric_subset)),
                    "feature_count_categorical": int(len(categorical_features)),
                }
            )
            coefficients = extract_named_coefficients(fitted)
            coef_rows.append(
                {
                    "scenario": scenario,
                    "model": model_name,
                    "median_household_income_coef": float(coefficients.get("num__median_household_income", np.nan)),
                    "per_capita_personal_income_coef": float(coefficients.get("num__per_capita_personal_income", np.nan)),
                    "rent_to_income_ratio_coef": float(coefficients.get("num__rent_to_income_ratio", np.nan)),
                    "home_value_to_income_ratio_coef": float(coefficients.get("num__home_value_to_income_ratio", np.nan)),
                    "housing_pressure_index_coef": float(coefficients.get("num__housing_pressure_index", np.nan)),
                }
            )

    metrics_df = pd.DataFrame(metrics_rows).sort_values(["scenario", "rmse", "mae", "model"]).reset_index(drop=True)
    coef_df = pd.DataFrame(coef_rows).sort_values(["model", "scenario"]).reset_index(drop=True)
    metrics_output_path.parent.mkdir(parents=True, exist_ok=True)
    coef_output_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_df.to_csv(metrics_output_path, index=False)
    coef_df.to_csv(coef_output_path, index=False)
    return metrics_df, coef_df


def run_interpretation(
    feature_path: Path,
    metrics_path: Path,
    models_dir: Path,
    permutation_output_path: Path,
    ablation_metrics_path: Path,
    coefficient_shift_path: Path,
    summary_path: Path,
    test_years: int,
) -> None:
    importance = run_permutation_importance(
        feature_path=feature_path,
        metrics_path=metrics_path,
        models_dir=models_dir,
        output_path=permutation_output_path,
        test_years=test_years,
    )
    ablation_metrics, coefficient_shift = run_housing_ablation(
        feature_path=feature_path,
        metrics_output_path=ablation_metrics_path,
        coef_output_path=coefficient_shift_path,
        test_years=test_years,
    )

    best_feature = importance.iloc[0]["feature"] if not importance.empty else ""
    with_housing_best = ablation_metrics[ablation_metrics["scenario"].eq("with_housing")].sort_values(["rmse", "mae"]).iloc[0]
    no_housing_best = ablation_metrics[ablation_metrics["scenario"].eq("no_housing")].sort_values(["rmse", "mae"]).iloc[0]
    summary = pd.DataFrame(
        [
            {
                "best_permutation_feature": best_feature,
                "best_with_housing_model": with_housing_best["model"],
                "best_with_housing_rmse": float(with_housing_best["rmse"]),
                "best_no_housing_model": no_housing_best["model"],
                "best_no_housing_rmse": float(no_housing_best["rmse"]),
                "housing_rmse_gain": float(no_housing_best["rmse"] - with_housing_best["rmse"]),
            }
        ]
    )
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(summary_path, index=False)
    print(f"interpretation outputs: {permutation_output_path.parent}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "data" / "processed" / "us_state_year_features.csv")
    parser.add_argument("--metrics", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "model_metrics.csv")
    parser.add_argument("--models-dir", type=Path, default=PROJECT_ROOT / "models")
    parser.add_argument("--permutation-output", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "permutation_importance.csv")
    parser.add_argument("--ablation-metrics", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "housing_ablation_metrics.csv")
    parser.add_argument("--coefficient-shift", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "income_housing_coefficient_shift.csv")
    parser.add_argument("--summary", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "interpretation_summary.csv")
    parser.add_argument("--test-years", type=int, default=2)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_interpretation(
        feature_path=args.input,
        metrics_path=args.metrics,
        models_dir=args.models_dir,
        permutation_output_path=args.permutation_output,
        ablation_metrics_path=args.ablation_metrics,
        coefficient_shift_path=args.coefficient_shift,
        summary_path=args.summary,
        test_years=args.test_years,
    )


if __name__ == "__main__":
    main()
