"""Treatment recommendation engine built from prediction histories."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4

from utils.storage import load_json, save_json


DISCLAIMER = (
    "This system provides decision-support recommendations and does not replace professional medical judgment."
)

RECOMMENDATION_LIBRARY = {
    "Diabetes": {
        "Specialist Recommendation": ["Endocrinologist"],
        "Diagnostic Test Recommendation": ["HbA1c Test", "Fasting Blood Glucose Test"],
        "Lifestyle Recommendations": ["Blood Sugar Monitoring", "Exercise Plan", "Balanced low-glycemic diet"],
        "Medication Guidance Disclaimer": ["Medication decisions must be reviewed and prescribed by a licensed clinician."],
        "Follow-up Recommendation": ["Schedule follow-up in 2-4 weeks or sooner for high-risk symptoms."],
    },
    "Heart Disease": {
        "Specialist Recommendation": ["Cardiologist"],
        "Diagnostic Test Recommendation": ["ECG", "Echocardiogram", "Lipid Profile"],
        "Lifestyle Recommendations": ["Low Sodium Diet", "Heart-healthy exercise plan", "Smoking cessation support"],
        "Medication Guidance Disclaimer": ["Cardiac medication plans require clinician review and monitoring."],
        "Follow-up Recommendation": ["Schedule cardiology follow-up based on risk level and symptom severity."],
    },
    "Kidney Disease": {
        "Specialist Recommendation": ["Nephrologist"],
        "Diagnostic Test Recommendation": ["Creatinine Test", "Kidney Function Test", "Urine Albumin Test"],
        "Lifestyle Recommendations": ["Hydration Monitoring", "Blood pressure control", "Kidney-friendly diet review"],
        "Medication Guidance Disclaimer": ["Medication dosage and kidney safety must be reviewed by a clinician."],
        "Follow-up Recommendation": ["Schedule renal function follow-up and repeat labs as clinically indicated."],
    },
}


def utc_now() -> str:
    """Return an ISO-formatted UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def visible_disease_predictions(user: dict[str, str]) -> list[dict[str, object]]:
    """Return disease prediction events visible to the current role."""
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


def visible_outcomes(user: dict[str, str]) -> list[dict[str, object]]:
    """Return outcome prediction events visible to the current role."""
    history = load_json("outcomes.json", default=[])
    if user.get("role") == "patient":
        return [item for item in history if item.get("created_by") == user.get("id")]
    if user.get("role") in {"doctor", "admin"}:
        return history
    return []


def visible_recommendations(user: dict[str, str]) -> list[dict[str, object]]:
    """Return treatment recommendations visible to the current role."""
    recommendations = load_json("treatment_recommendations.json", default=[])
    if user.get("role") == "patient":
        return [item for item in recommendations if item.get("patient_user_id") == user.get("id")]
    if user.get("role") in {"doctor", "admin"}:
        return recommendations
    return []


def highest_risk_result(prediction: dict[str, object]) -> dict[str, object] | None:
    """Return the highest probability disease result in a prediction event."""
    results = prediction.get("results", [])
    if not isinstance(results, list) or not results:
        return None
    return max(results, key=lambda item: float(item.get("probability_score", 0)))


def recommendation_payload(disease: str, risk_level: str, outcome: dict[str, object] | None) -> dict[str, list[str]]:
    """Generate recommendation categories for a disease and outcome context."""
    base = RECOMMENDATION_LIBRARY.get(disease, RECOMMENDATION_LIBRARY["Diabetes"])
    recommendations = {category: list(items) for category, items in base.items()}

    if risk_level == "High":
        recommendations["Follow-up Recommendation"].append("Prioritize urgent clinical review due to high predicted risk.")
    elif risk_level == "Medium":
        recommendations["Follow-up Recommendation"].append("Arrange routine follow-up and monitor symptoms closely.")

    if outcome:
        result = outcome.get("result", {})
        if result.get("icu_requirement") == "Yes":
            recommendations["Follow-up Recommendation"].append("Review ICU readiness and escalation criteria.")
        if float(result.get("readmission_risk", 0) or 0) > 70:
            recommendations["Lifestyle Recommendations"].append("Create discharge education and readmission prevention plan.")
        if float(result.get("expected_stay", 0) or 0) > 7:
            recommendations["Follow-up Recommendation"].append("Plan extended care coordination before discharge.")

    return recommendations


def find_related_outcome(prediction: dict[str, object], outcomes: list[dict[str, object]]) -> dict[str, object] | None:
    """Find the newest outcome prediction for the same patient."""
    patient_id = prediction.get("created_by")
    matches = [item for item in outcomes if item.get("created_by") == patient_id]
    return sorted(matches, key=lambda item: str(item.get("created_at", "")), reverse=True)[0] if matches else None


def create_recommendation(
    prediction: dict[str, object],
    outcome: dict[str, object] | None,
    created_by: dict[str, str],
    symptoms: str = "",
) -> dict[str, object]:
    """Create and persist a treatment recommendation from prediction context."""
    result = highest_risk_result(prediction)
    if result is None:
        raise ValueError("Selected disease prediction has no result data.")

    disease = str(result.get("predicted_disease", "Diabetes"))
    risk = str(result.get("risk_level", "Low"))
    record = {
        "id": str(uuid4()),
        "created_at": utc_now(),
        "created_by": created_by.get("id", ""),
        "created_by_name": created_by.get("name", ""),
        "patient_user_id": prediction.get("created_by", ""),
        "patient_name": prediction.get("created_by_name", ""),
        "prediction_id": prediction.get("id", ""),
        "outcome_id": outcome.get("id", "") if outcome else "",
        "symptoms": symptoms.strip(),
        "disease": disease,
        "probability_score": result.get("probability_score", 0),
        "risk_level": risk,
        "recommendations": recommendation_payload(disease, risk, outcome),
        "doctor_notes": "",
        "custom_treatment_plan": "",
        "disclaimer": DISCLAIMER,
    }

    recommendations = load_json("treatment_recommendations.json", default=[])
    recommendations.append(record)
    save_json("treatment_recommendations.json", recommendations)
    return record


def update_doctor_guidance(
    recommendation_id: str,
    doctor_notes: str,
    custom_treatment_plan: str,
    user: dict[str, str],
) -> dict[str, object]:
    """Add doctor notes and custom treatment plan to a recommendation."""
    if user.get("role") not in {"doctor", "admin"}:
        raise PermissionError("Only doctors and admins can update treatment guidance.")

    recommendations = load_json("treatment_recommendations.json", default=[])
    updated: dict[str, object] | None = None
    for recommendation in recommendations:
        if recommendation.get("id") != recommendation_id:
            continue
        recommendation["doctor_notes"] = doctor_notes.strip()
        recommendation["custom_treatment_plan"] = custom_treatment_plan.strip()
        recommendation["updated_at"] = utc_now()
        recommendation["updated_by"] = user.get("id", "")
        recommendation["updated_by_name"] = user.get("name", "")
        updated = recommendation
        break

    if updated is None:
        raise ValueError("Treatment recommendation not found.")
    save_json("treatment_recommendations.json", recommendations)
    return updated


def category_distribution(records: list[dict[str, object]]) -> list[dict[str, object]]:
    """Return recommendation category counts for charts."""
    counter: Counter[str] = Counter()
    for record in records:
        recommendations = record.get("recommendations", {})
        if isinstance(recommendations, dict):
            for category, items in recommendations.items():
                counter[category] += len(items) if isinstance(items, list) else 1
    return [{"Category": category, "Count": count} for category, count in counter.items()]


def disease_recommendation_analysis(records: list[dict[str, object]]) -> list[dict[str, object]]:
    """Return disease/category counts for charts."""
    rows = []
    for record in records:
        disease = str(record.get("disease", "Unknown"))
        recommendations = record.get("recommendations", {})
        if not isinstance(recommendations, dict):
            continue
        for category, items in recommendations.items():
            rows.append(
                {
                    "Disease": disease,
                    "Category": category,
                    "Count": len(items) if isinstance(items, list) else 1,
                }
            )
    return rows
