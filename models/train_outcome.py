"""Train patient outcome prediction models."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor, VotingClassifier, VotingRegressor
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier, XGBRegressor


BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_PATH = BASE_DIR / "datasets" / "outcome.csv"
MODEL_PATH = BASE_DIR / "models" / "outcome_model.pkl"
METRICS_PATH = BASE_DIR / "models" / "outcome_metrics.json"

FEATURE_COLUMNS = [
    "age",
    "gender",
    "disease_type",
    "blood_pressure",
    "glucose",
    "cholesterol",
    "bmi",
    "previous_hospitalizations",
    "severity_score",
]
NUMERIC_COLUMNS = [
    "age",
    "blood_pressure",
    "glucose",
    "cholesterol",
    "bmi",
    "previous_hospitalizations",
    "severity_score",
]
CATEGORICAL_COLUMNS = ["gender", "disease_type"]
TARGETS = ["recovery_probability", "icu_requirement", "readmission_risk", "expected_stay"]


def preprocessor() -> ColumnTransformer:
    """Build a shared feature preprocessor."""
    return ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), NUMERIC_COLUMNS),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_COLUMNS),
        ]
    )


def regression_model() -> Pipeline:
    """Build a Random Forest and XGBoost regression ensemble."""
    model = VotingRegressor(
        estimators=[
            ("random_forest", RandomForestRegressor(n_estimators=140, random_state=42)),
            (
                "xgboost",
                XGBRegressor(
                    n_estimators=90,
                    max_depth=3,
                    learning_rate=0.08,
                    objective="reg:squarederror",
                    random_state=42,
                ),
            ),
        ]
    )
    return Pipeline([("preprocessor", preprocessor()), ("model", model)])


def classification_model() -> Pipeline:
    """Build a Random Forest and XGBoost classification ensemble."""
    model = VotingClassifier(
        estimators=[
            ("random_forest", RandomForestClassifier(n_estimators=140, random_state=42)),
            (
                "xgboost",
                XGBClassifier(
                    n_estimators=90,
                    max_depth=3,
                    learning_rate=0.08,
                    eval_metric="logloss",
                    random_state=42,
                ),
            ),
        ],
        voting="soft",
    )
    return Pipeline([("preprocessor", preprocessor()), ("model", model)])


def train_outcome_models() -> dict[str, dict[str, float]]:
    """Train and persist all outcome prediction models."""
    data = pd.read_csv(DATASET_PATH)
    x = data[FEATURE_COLUMNS]
    y = data[TARGETS]
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.25, random_state=42)

    models = {
        "recovery_probability": regression_model(),
        "icu_requirement": classification_model(),
        "readmission_risk": regression_model(),
        "expected_stay": regression_model(),
    }
    metrics: dict[str, dict[str, float]] = {}

    for target, model in models.items():
        model.fit(x_train, y_train[target])
        prediction = model.predict(x_test)
        if target == "icu_requirement":
            probabilities = model.predict_proba(x_test)[:, 1]
            metrics[target] = {
                "accuracy": float(round(accuracy_score(y_test[target], prediction), 4)),
                "roc_auc": float(round(roc_auc_score(y_test[target], probabilities), 4)),
            }
        else:
            metrics[target] = {
                "mae": float(round(mean_absolute_error(y_test[target], prediction), 4)),
                "r2_score": float(round(r2_score(y_test[target], prediction), 4)),
            }

    joblib.dump({"models": models, "feature_columns": FEATURE_COLUMNS}, MODEL_PATH)
    with METRICS_PATH.open("w", encoding="utf-8") as file:
        json.dump(metrics, file, indent=2, sort_keys=True)
        file.write("\n")
    return metrics


if __name__ == "__main__":
    print(train_outcome_models())
