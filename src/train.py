"""Train baseline models for the USA state-year panel."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LassoCV, LinearRegression, RidgeCV
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TARGET = "fertility_rate"
TIME_COLUMN = "year"
GROUP_COLUMN = "state_fips"

NUMERIC_FEATURE_CANDIDATES = [
    "year",
    "fertility_rate_lag1",
    "median_household_income",
    "per_capita_personal_income",
    "median_gross_rent",
    "median_home_value",
    "unemployment_rate",
    "female_15_44_share",
    "rent_to_income_ratio",
    "home_value_to_income_ratio",
    "housing_pressure_index",
]
CATEGORICAL_FEATURE_CANDIDATES = ["state_fips"]


def load_feature_panel(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Feature panel not found: {path}")
    df = pd.read_csv(path, dtype={"state_fips": str}).sort_values([GROUP_COLUMN, TIME_COLUMN]).reset_index(drop=True)
    required = {GROUP_COLUMN, TIME_COLUMN, TARGET}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Feature panel is missing columns: {sorted(missing)}")
    return df


def mark_model_ready(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "model_ready_core" not in out.columns:
        core = [column for column in ["fertility_rate", "median_household_income", "median_gross_rent", "median_home_value", "per_capita_personal_income", "unemployment_rate"] if column in out.columns]
        out["model_ready_core"] = out[core].notna().all(axis=1)
    out["model_ready_core"] = out["model_ready_core"].astype(bool)
    return out


def build_modeling_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = mark_model_ready(df)
    out = out.loc[out["model_ready_core"]].copy()
    required = [TARGET, GROUP_COLUMN, TIME_COLUMN]
    missing = [column for column in required if column not in out.columns]
    if missing:
        raise ValueError(f"Modeling frame is missing required columns: {missing}")
    return out.sort_values([GROUP_COLUMN, TIME_COLUMN]).reset_index(drop=True)


def split_train_test(df: pd.DataFrame, test_years: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    years = sorted(df[TIME_COLUMN].dropna().unique().tolist())
    if len(years) <= test_years:
        raise ValueError(f"Need more than {test_years} unique years for a time split; got {years}")
    test_year_values = years[-test_years:]
    train = df[~df[TIME_COLUMN].isin(test_year_values)].copy()
    test = df[df[TIME_COLUMN].isin(test_year_values)].copy()
    if train.empty or test.empty:
        raise ValueError("Train/test split produced an empty partition")
    return train, test


def get_feature_lists(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    numeric_features = [column for column in NUMERIC_FEATURE_CANDIDATES if column in df.columns]
    categorical_features = [column for column in CATEGORICAL_FEATURE_CANDIDATES if column in df.columns]
    if "fertility_rate_lag1" not in numeric_features:
        raise ValueError("Expected fertility_rate_lag1 in the feature panel before training")
    return numeric_features, categorical_features


def build_preprocessor(numeric_features: list[str], categorical_features: list[str]) -> ColumnTransformer:
    transformers = []
    if numeric_features:
        transformers.append(
            (
                "num",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                numeric_features,
            )
        )
    if categorical_features:
        transformers.append(
            (
                "cat",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_features,
            )
        )
    return ColumnTransformer(transformers=transformers)


def build_estimators(preprocessor: ColumnTransformer) -> dict[str, object]:
    return {
        "linear_regression": Pipeline([("preprocessor", preprocessor), ("model", LinearRegression())]),
        "ridge_cv": Pipeline([("preprocessor", preprocessor), ("model", RidgeCV(alphas=np.logspace(-2, 3, 12)))]),
        "lasso_cv": Pipeline([("preprocessor", preprocessor), ("model", LassoCV(alphas=np.logspace(-4, 1, 12), cv=3, max_iter=20000, random_state=42))]),
        "random_forest": Pipeline(
            [
                ("preprocessor", preprocessor),
                (
                    "model",
                    RandomForestRegressor(
                        n_estimators=400,
                        random_state=42,
                        min_samples_leaf=3,
                        n_jobs=1,
                    ),
                ),
            ]
        ),
    }


def evaluate_predictions(y_true: pd.Series, y_pred: np.ndarray) -> dict[str, float]:
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": rmse,
        "r2": float(r2_score(y_true, y_pred)),
    }


def build_baselines(train: pd.DataFrame, test: pd.DataFrame) -> dict[str, np.ndarray]:
    mean_prediction = np.full(shape=len(test), fill_value=float(train[TARGET].mean()))
    last_value_prediction = test["fertility_rate_lag1"].to_numpy(dtype=float)
    return {"baseline_mean": mean_prediction, "baseline_last_value": last_value_prediction}


def train_models(
    input_path: Path,
    metrics_path: Path,
    predictions_path: Path,
    models_dir: Path,
    split_summary_path: Path,
    test_years: int = 2,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = build_modeling_frame(load_feature_panel(input_path))
    train, test = split_train_test(df, test_years=test_years)
    numeric_features, categorical_features = get_feature_lists(df)

    X_train = train[numeric_features + categorical_features]
    X_test = test[numeric_features + categorical_features]
    y_train = train[TARGET]
    y_test = test[TARGET]

    metrics_rows = []
    predictions = test[[GROUP_COLUMN, "state_name", TIME_COLUMN, TARGET]].copy()

    baselines = build_baselines(train, test)
    for model_name, y_pred in baselines.items():
        scores = evaluate_predictions(y_test, y_pred)
        metrics_rows.append(
            {
                "model": model_name,
                **scores,
                "train_rows": int(len(train)),
                "test_rows": int(len(test)),
                "train_year_start": int(train[TIME_COLUMN].min()),
                "train_year_end": int(train[TIME_COLUMN].max()),
                "test_year_start": int(test[TIME_COLUMN].min()),
                "test_year_end": int(test[TIME_COLUMN].max()),
            }
        )
        predictions[model_name] = y_pred

    preprocessor = build_preprocessor(numeric_features, categorical_features)
    estimators = build_estimators(preprocessor)
    models_dir.mkdir(parents=True, exist_ok=True)

    for model_name, estimator in estimators.items():
        fitted = estimator.fit(X_train, y_train)
        y_pred = fitted.predict(X_test)
        scores = evaluate_predictions(y_test, y_pred)
        metrics_rows.append(
            {
                "model": model_name,
                **scores,
                "train_rows": int(len(train)),
                "test_rows": int(len(test)),
                "train_year_start": int(train[TIME_COLUMN].min()),
                "train_year_end": int(train[TIME_COLUMN].max()),
                "test_year_start": int(test[TIME_COLUMN].min()),
                "test_year_end": int(test[TIME_COLUMN].max()),
            }
        )
        predictions[model_name] = y_pred
        joblib.dump(fitted, models_dir / f"{model_name}.joblib")

    metrics = pd.DataFrame(metrics_rows).sort_values(["rmse", "mae", "model"]).reset_index(drop=True)
    split_summary = pd.DataFrame(
        [
            {
                "train_rows": int(len(train)),
                "test_rows": int(len(test)),
                "train_year_start": int(train[TIME_COLUMN].min()),
                "train_year_end": int(train[TIME_COLUMN].max()),
                "test_year_start": int(test[TIME_COLUMN].min()),
                "test_year_end": int(test[TIME_COLUMN].max()),
                "feature_count_numeric": int(len(numeric_features)),
                "feature_count_categorical": int(len(categorical_features)),
            }
        ]
    )
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    predictions_path.parent.mkdir(parents=True, exist_ok=True)
    split_summary_path.parent.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(metrics_path, index=False)
    predictions.to_csv(predictions_path, index=False)
    split_summary.to_csv(split_summary_path, index=False)
    (models_dir / "model_config.json").write_text(
        json.dumps(
            {
                "numeric_features": numeric_features,
                "categorical_features": categorical_features,
                "target": TARGET,
                "test_years": test_years,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"trained models: {metrics_path} ({len(metrics)} rows)")
    return metrics, predictions


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "data" / "processed" / "us_state_year_features.csv")
    parser.add_argument("--metrics", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "model_metrics.csv")
    parser.add_argument("--predictions", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "model_predictions.csv")
    parser.add_argument("--models-dir", type=Path, default=PROJECT_ROOT / "models")
    parser.add_argument("--split-summary", type=Path, default=PROJECT_ROOT / "reports" / "tables" / "train_split_summary.csv")
    parser.add_argument("--test-years", type=int, default=2)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    train_models(
        input_path=args.input,
        metrics_path=args.metrics,
        predictions_path=args.predictions,
        models_dir=args.models_dir,
        split_summary_path=args.split_summary,
        test_years=args.test_years,
    )


if __name__ == "__main__":
    main()
