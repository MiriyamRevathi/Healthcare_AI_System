"""Shared training pipeline for disease prediction models."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier


BASE_DIR = Path(__file__).resolve().parent.parent
DATASETS_DIR = BASE_DIR / "datasets"
MODELS_DIR = BASE_DIR / "models"
METRICS_PATH = MODELS_DIR / "model_metrics.json"

FEATURE_COLUMNS = [
    "age",
    "gender",
    "bmi",
    "blood_pressure",
    "glucose",
    "cholesterol",
    "smoking_status",
    "family_history",
]
NUMERIC_COLUMNS = ["age", "bmi", "blood_pressure", "glucose", "cholesterol"]
CATEGORICAL_COLUMNS = ["gender", "smoking_status", "family_history"]


def build_model(random_state: int = 42) -> Pipeline:
    """Build an ensemble using Random Forest, XGBoost, and Logistic Regression."""
    preprocessor = ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), NUMERIC_COLUMNS),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_COLUMNS),
        ]
    )
    classifier = VotingClassifier(
        estimators=[
            ("random_forest", RandomForestClassifier(n_estimators=120, random_state=random_state)),
            (
                "xgboost",
                XGBClassifier(
                    n_estimators=80,
                    max_depth=3,
                    learning_rate=0.08,
                    eval_metric="logloss",
                    random_state=random_state,
                ),
            ),
            ("logistic_regression", LogisticRegression(max_iter=1000, random_state=random_state)),
        ],
        voting="soft",
    )
    return Pipeline([("preprocessor", preprocessor), ("classifier", classifier)])


def load_metrics() -> dict[str, dict[str, float]]:
    """Load saved model metrics."""
    if not METRICS_PATH.exists():
        return {}
    with METRICS_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_metrics(disease_key: str, metrics: dict[str, float]) -> None:
    """Merge and persist metrics for a disease model."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    all_metrics = load_metrics()
    all_metrics[disease_key] = metrics
    with METRICS_PATH.open("w", encoding="utf-8") as file:
        json.dump(all_metrics, file, indent=2, sort_keys=True)
        file.write("\n")


def train_disease_model(disease_key: str, dataset_filename: str, model_filename: str) -> dict[str, float]:
    """Train, evaluate, and save a disease prediction model."""
    dataset_path = DATASETS_DIR / dataset_filename
    data = pd.read_csv(dataset_path)
    x = data[FEATURE_COLUMNS]
    y = data["target"]

    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=0.25,
        random_state=42,
        stratify=y,
    )
    model = build_model()
    model.fit(x_train, y_train)

    predictions = model.predict(x_test)
    probabilities = model.predict_proba(x_test)[:, 1]
    metrics = {
        "accuracy": float(round(accuracy_score(y_test, predictions), 4)),
        "precision": float(round(precision_score(y_test, predictions, zero_division=0), 4)),
        "recall": float(round(recall_score(y_test, predictions, zero_division=0), 4)),
        "f1_score": float(round(f1_score(y_test, predictions, zero_division=0), 4)),
        "roc_auc": float(round(roc_auc_score(y_test, probabilities), 4)),
    }

    model_path = MODELS_DIR / model_filename
    joblib.dump(model, model_path)
    save_metrics(disease_key, metrics)
    return metrics
