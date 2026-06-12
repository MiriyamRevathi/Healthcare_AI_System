"""Disease prediction runtime engine."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import joblib
import pandas as pd

from utils.storage import load_json, save_json


BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
MODEL_FILES = {
    "diabetes": "diabetes_model.pkl",
    "heart_disease": "heart_model.pkl",
    "kidney_disease": "kidney_model.pkl",
}
DISEASE_LABELS = {
    "diabetes": "Diabetes",
    "heart_disease": "Heart Disease",
    "kidney_disease": "Kidney Disease",
}


def load_models() -> dict[str, object | None]:
    """Load trained disease models from disk."""
    models: dict[str, object | None] = {}
    for disease_key, filename in MODEL_FILES.items():
        model_path = MODELS_DIR / filename
        if not model_path.exists():
            models[disease_key] = None
            continue
        try:
            models[disease_key] = joblib.load(model_path)
        except Exception:
            models[disease_key] = None
    return models


def risk_level(probability: float) -> str:
    """Map a probability percentage to a risk level."""
    if probability <= 30:
        return "Low"
    if probability <= 70:
        return "Medium"
    return "High"


def input_frame(
    age: int,
    gender: str,
    bmi: float,
    blood_pressure: int,
    glucose: int,
    cholesterol: int,
    smoking_status: str,
    family_history: str,
) -> pd.DataFrame:
    """Create a single-row input frame for trained pipelines."""
    return pd.DataFrame(
        [
            {
                "age": age,
                "gender": gender,
                "bmi": bmi,
                "blood_pressure": blood_pressure,
                "glucose": glucose,
                "cholesterol": cholesterol,
                "smoking_status": smoking_status,
                "family_history": family_history,
            }
        ]
    )


def heuristic_probability(disease_key: str, row: pd.DataFrame) -> float:
    """Return a deterministic fallback probability if a trained model is unavailable."""
    values = row.iloc[0]
    score = 0.0
    score += min(float(values["age"]) / 90, 1) * 18
    score += min(float(values["bmi"]) / 40, 1) * 14
    score += min(float(values["blood_pressure"]) / 180, 1) * 16
    score += min(float(values["glucose"]) / 220, 1) * 18
    score += min(float(values["cholesterol"]) / 300, 1) * 14
    score += 10 if values["smoking_status"] == "Yes" else 0
    score += 10 if values["family_history"] == "Yes" else 0

    disease_adjustment = {
        "diabetes": min(float(values["glucose"]) / 220, 1) * 8,
        "heart_disease": min(float(values["cholesterol"]) / 300, 1) * 8,
        "kidney_disease": min(float(values["blood_pressure"]) / 180, 1) * 8,
    }
    return round(min(score + disease_adjustment[disease_key], 100), 2)


def predict_disease(disease_key: str, row: pd.DataFrame) -> dict[str, object]:
    """Predict risk for a disease using a trained model or fallback scoring."""
    model = load_models().get(disease_key)
    if model is None:
        probability = heuristic_probability(disease_key, row)
        model_available = False
    else:
        try:
            probability = round(float(model.predict_proba(row)[0][1]) * 100, 2)
            model_available = True
        except Exception:
            probability = heuristic_probability(disease_key, row)
            model_available = False

    return {
        "disease_key": disease_key,
        "predicted_disease": DISEASE_LABELS[disease_key],
        "probability_score": probability,
        "risk_level": risk_level(probability),
        "model_available": model_available,
    }


def predict_diabetes(row: pd.DataFrame) -> dict[str, object]:
    """Predict diabetes risk."""
    return predict_disease("diabetes", row)


def predict_heart(row: pd.DataFrame) -> dict[str, object]:
    """Predict heart disease risk."""
    return predict_disease("heart_disease", row)


def predict_kidney(row: pd.DataFrame) -> dict[str, object]:
    """Predict kidney disease risk."""
    return predict_disease("kidney_disease", row)


def predict_all(row: pd.DataFrame) -> list[dict[str, object]]:
    """Predict all supported disease risks."""
    return [predict_diabetes(row), predict_heart(row), predict_kidney(row)]


def save_prediction_history(user: dict[str, str], inputs: dict[str, object], results: list[dict[str, object]]) -> None:
    """Append a disease prediction event to data/predictions.json."""
    history = load_json("predictions.json", default=[])
    history.append(
        {
            "id": str(uuid4()),
            "prediction_type": "disease_risk",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user["id"],
            "created_by_name": user.get("name", ""),
            "created_by_role": user.get("role", ""),
            "inputs": inputs,
            "results": results,
        }
    )
    save_json("predictions.json", history)


def visible_prediction_history(user: dict[str, str]) -> list[dict[str, object]]:
    """Return disease prediction history visible to a user role."""
    history = [
        item
        for item in load_json("predictions.json", default=[])
        if item.get("prediction_type") == "disease_risk"
    ]
    if user.get("role") == "patient":
        return [item for item in history if item.get("created_by") == user.get("id")]
    if user.get("role") in {"doctor", "admin"}:
        return history
    return []
