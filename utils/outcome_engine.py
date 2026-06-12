"""Patient outcome prediction engine."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import joblib
import pandas as pd

from utils.storage import load_json, save_json


BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "outcome_model.pkl"


def load_outcome_model() -> dict[str, object] | None:
    """Load the trained outcome model bundle."""
    if not MODEL_PATH.exists():
        return None
    try:
        return joblib.load(MODEL_PATH)
    except Exception:
        return None


def risk_level(value: float) -> str:
    """Return a Low/Medium/High risk label for percentage values."""
    if value <= 30:
        return "Low"
    if value <= 70:
        return "Medium"
    return "High"


def input_frame(
    age: int,
    gender: str,
    disease_type: str,
    blood_pressure: int,
    glucose: int,
    cholesterol: int,
    bmi: float,
    previous_hospitalizations: int,
    severity_score: int,
) -> pd.DataFrame:
    """Build a model-ready single-row input frame."""
    return pd.DataFrame(
        [
            {
                "age": age,
                "gender": gender,
                "disease_type": disease_type,
                "blood_pressure": blood_pressure,
                "glucose": glucose,
                "cholesterol": cholesterol,
                "bmi": bmi,
                "previous_hospitalizations": previous_hospitalizations,
                "severity_score": severity_score,
            }
        ]
    )


def fallback_prediction(row: pd.DataFrame) -> dict[str, object]:
    """Return a deterministic fallback prediction when no trained model exists."""
    values = row.iloc[0]
    severity = float(values["severity_score"])
    admissions = float(values["previous_hospitalizations"])
    pressure_factor = min(float(values["blood_pressure"]) / 190, 1)
    glucose_factor = min(float(values["glucose"]) / 230, 1)
    bmi_factor = min(float(values["bmi"]) / 45, 1)

    recovery = max(5, min(98, 100 - (severity * 6.5) - (admissions * 4) - (pressure_factor * 8)))
    icu_probability = max(0, min(100, (severity * 8) + (admissions * 7) + (pressure_factor * 14)))
    readmission = max(0, min(100, (severity * 6) + (admissions * 9) + (glucose_factor * 10) + (bmi_factor * 8)))
    expected_stay = max(1, min(30, 1.5 + (severity * 1.1) + (admissions * 1.2)))

    return {
        "recovery_probability": round(recovery, 2),
        "icu_requirement": "Yes" if icu_probability >= 50 else "No",
        "icu_probability": round(icu_probability, 2),
        "readmission_risk": round(readmission, 2),
        "expected_stay": round(expected_stay, 1),
        "model_available": False,
    }


def predict_outcome(row: pd.DataFrame) -> dict[str, object]:
    """Predict recovery, ICU requirement, readmission risk, and stay duration."""
    bundle = load_outcome_model()
    if bundle is None:
        prediction = fallback_prediction(row)
    else:
        try:
            models = bundle["models"]
            recovery = float(models["recovery_probability"].predict(row)[0])
            icu_class = int(models["icu_requirement"].predict(row)[0])
            icu_probability = float(models["icu_requirement"].predict_proba(row)[0][1]) * 100
            readmission = float(models["readmission_risk"].predict(row)[0])
            expected_stay = float(models["expected_stay"].predict(row)[0])
            prediction = {
                "recovery_probability": round(max(0, min(recovery, 100)), 2),
                "icu_requirement": "Yes" if icu_class == 1 else "No",
                "icu_probability": round(max(0, min(icu_probability, 100)), 2),
                "readmission_risk": round(max(0, min(readmission, 100)), 2),
                "expected_stay": round(max(1, expected_stay), 1),
                "model_available": True,
            }
        except Exception:
            prediction = fallback_prediction(row)

    prediction["recovery_level"] = risk_level(100 - float(prediction["recovery_probability"]))
    prediction["icu_risk_level"] = risk_level(float(prediction["icu_probability"]))
    prediction["readmission_risk_level"] = risk_level(float(prediction["readmission_risk"]))
    return prediction


def save_outcome_history(user: dict[str, str], inputs: dict[str, object], result: dict[str, object]) -> None:
    """Append an outcome prediction event to data/outcomes.json."""
    history = load_json("outcomes.json", default=[])
    history.append(
        {
            "id": str(uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user["id"],
            "created_by_name": user.get("name", ""),
            "created_by_role": user.get("role", ""),
            "inputs": inputs,
            "result": result,
        }
    )
    save_json("outcomes.json", history)


def visible_outcome_history(user: dict[str, str]) -> list[dict[str, object]]:
    """Return outcome prediction history visible to the current role."""
    history = load_json("outcomes.json", default=[])
    if user.get("role") == "patient":
        return [item for item in history if item.get("created_by") == user.get("id")]
    if user.get("role") in {"doctor", "admin"}:
        return history
    return []
