"""Role-aware AI chatbot assistant with rule-based and optional OpenAI modes."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from uuid import uuid4

from utils.storage import load_json, save_json


SUGGESTED_QUESTIONS = [
    "What does my disease prediction mean?",
    "Explain my outcome prediction.",
    "Explain my treatment recommendation.",
    "How do I book an appointment?",
    "What does this OCR report mean?",
    "What is diabetes?",
    "What is heart disease?",
    "What should I do next?",
]

DISCLAIMER = (
    "I can provide general healthcare guidance and system help, but I do not replace professional medical advice. "
    "For urgent symptoms or emergencies, contact a qualified clinician or emergency services immediately."
)


def utc_now() -> str:
    """Return an ISO UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def load_chat_history(user: dict[str, str]) -> list[dict[str, object]]:
    """Load chat history for the current user."""
    history = load_json("chat_history.json", default=[])
    return [item for item in history if item.get("user_id") == user.get("id")]


def save_chat(user: dict[str, str], message: str, response: str, mode: str) -> dict[str, object]:
    """Persist a chat turn."""
    record = {
        "id": str(uuid4()),
        "user_id": user.get("id", ""),
        "user_name": user.get("name", ""),
        "role": user.get("role", ""),
        "message": message,
        "response": response,
        "mode": mode,
        "created_at": utc_now(),
    }
    history = load_json("chat_history.json", default=[])
    history.append(record)
    save_json("chat_history.json", history)
    return record


def clear_chat_history(user: dict[str, str]) -> None:
    """Clear chat history for the current user."""
    history = load_json("chat_history.json", default=[])
    remaining = [item for item in history if item.get("user_id") != user.get("id")]
    save_json("chat_history.json", remaining)


def latest_user_records(user: dict[str, str]) -> dict[str, object]:
    """Collect lightweight context for role-aware answers."""
    predictions = [
        item
        for item in load_json("predictions.json", default=[])
        if item.get("prediction_type") == "disease_risk"
        and (user.get("role") != "patient" or item.get("created_by") == user.get("id"))
    ]
    outcomes = [
        item
        for item in load_json("outcomes.json", default=[])
        if user.get("role") != "patient" or item.get("created_by") == user.get("id")
    ]
    treatments = [
        item
        for item in load_json("treatment_recommendations.json", default=[])
        if user.get("role") != "patient" or item.get("patient_user_id") == user.get("id")
    ]
    reports = [
        item
        for item in load_json("report_analysis.json", default=[])
        if user.get("role") != "patient" or item.get("uploaded_by") == user.get("id")
    ]
    appointments = [
        item
        for item in load_json("appointments.json", default=[])
        if user.get("role") != "patient" or item.get("patient_user_id") == user.get("id")
    ]
    return {
        "predictions": predictions[-3:],
        "outcomes": outcomes[-3:],
        "treatments": treatments[-3:],
        "reports": reports[-3:],
        "appointments": appointments[-3:],
    }


def disease_summary(context: dict[str, object]) -> str:
    """Summarize recent disease prediction context."""
    predictions = context["predictions"]
    if not predictions:
        return "I do not see a saved disease prediction yet. Open Disease Prediction, enter your values, and run a prediction first."
    latest = predictions[-1]
    results = latest.get("results", [])
    if not results:
        return "Your saved prediction does not include detailed disease results."
    lines = [
        f"{item.get('predicted_disease')}: {item.get('probability_score')}% risk, {item.get('risk_level')} level"
        for item in results
    ]
    return "Your latest disease prediction shows: " + "; ".join(lines) + ". Higher percentages mean the model found stronger risk signals in the entered values."


def outcome_summary(context: dict[str, object]) -> str:
    """Summarize recent outcome prediction context."""
    outcomes = context["outcomes"]
    if not outcomes:
        return "I do not see a saved outcome prediction yet. Use Outcome Prediction after disease prediction to estimate recovery and care needs."
    result = outcomes[-1].get("result", {})
    return (
        f"Your latest outcome prediction estimates recovery probability at {result.get('recovery_probability', 'N/A')}%, "
        f"ICU requirement as {result.get('icu_requirement', 'N/A')}, readmission risk at {result.get('readmission_risk', 'N/A')}%, "
        f"and expected stay around {result.get('expected_stay', 'N/A')} days."
    )


def treatment_summary(context: dict[str, object]) -> str:
    """Summarize treatment recommendation context."""
    treatments = context["treatments"]
    if not treatments:
        return "I do not see saved treatment recommendations yet. Generate them from the Treatment Recommendations page after prediction results exist."
    latest = treatments[-1]
    recommendations = latest.get("recommendations", {})
    parts = []
    if isinstance(recommendations, dict):
        for category, items in recommendations.items():
            if isinstance(items, list):
                parts.append(f"{category}: {', '.join(str(item) for item in items[:3])}")
    return "Your latest treatment recommendation is for " + str(latest.get("disease", "a condition")) + ". " + " | ".join(parts)


def ocr_summary(context: dict[str, object]) -> str:
    """Summarize OCR report context."""
    reports = context["reports"]
    if not reports:
        return "I do not see an analyzed OCR report yet. Upload a PDF or image on Medical Report Analysis to extract values and alerts."
    latest = reports[-1]
    analysis = latest.get("analysis", {})
    alerts = analysis.get("risk_alerts", [])
    if alerts:
        return f"Your latest OCR report was marked {analysis.get('overall_status')} with alerts: {', '.join(alerts)}."
    return f"Your latest OCR report was marked {analysis.get('overall_status', 'Unknown')} with no risk alerts detected."


def navigation_help(message: str, role: str) -> str:
    """Return system navigation guidance."""
    text = message.lower()
    if "appointment" in text or "book" in text:
        return "To book an appointment, open Book Appointment, choose a doctor, select an available date and slot, enter your reason, and submit the request."
    if "report" in text or "ocr" in text:
        return "To analyze a medical report, open Medical Report Analysis, upload a PDF or image, select the report type, and click Analyze Report."
    if "analytics" in text:
        return "Open Master Analytics for role-aware KPIs, charts, trends, utilization gauges, and CSV export."
    if "resource" in text:
        return "Open Resource Management to view availability. Doctors can request resources; admins can allocate, release, and manage inventory."
    if role == "admin":
        return "As admin, use the sidebar for analytics, resources, beds, staff scheduling, reports, emergency alerts, and user-facing modules."
    if role == "doctor":
        return "As doctor, use the sidebar for appointments, patient records, predictions, reports, emergency alerts, staff schedule, and treatment recommendations."
    return "Use the sidebar to open appointments, predictions, outcomes, treatment recommendations, OCR analysis, reports, alerts, and your profile."


def rule_based_response(message: str, user: dict[str, str]) -> str:
    """Generate a role-aware rule-based response."""
    text = message.lower()
    context = latest_user_records(user)

    if any(term in text for term in ["emergency", "chest pain", "cannot breathe", "severe"]):
        return DISCLAIMER + "\n\nIf symptoms are severe, sudden, or worsening, seek emergency medical care immediately."
    if "disease prediction" in text or "prediction mean" in text:
        return disease_summary(context)
    if "outcome" in text or "recovery" in text or "readmission" in text:
        return outcome_summary(context)
    if "treatment" in text or "recommendation" in text:
        return treatment_summary(context)
    if "ocr" in text or "medical report" in text or "report mean" in text:
        return ocr_summary(context)
    if "appointment" in text or "book" in text:
        return navigation_help(message, user.get("role", ""))
    if "medication" in text or "reminder" in text:
        return "For medication reminders, keep a written schedule, set phone alarms, and confirm dose/timing with your clinician or pharmacist. Never start, stop, or change medication without clinical guidance."
    if "diabetes" in text:
        return "Diabetes is a condition where blood glucose remains too high. Common management includes glucose monitoring, nutrition planning, activity, and clinician-guided medication when needed."
    if "heart disease" in text:
        return "Heart disease refers to conditions affecting the heart and blood vessels. Risk factors can include high blood pressure, cholesterol, smoking, diabetes, age, and family history."
    if "symptom" in text:
        return "Tell me your symptoms, duration, severity, age, and any warning signs. I can suggest what system module to use, but urgent or severe symptoms need professional care."
    if user.get("role") == "doctor" and any(term in text for term in ["clinical", "decision", "patient summary"]):
        return "For clinical decision support, review patient records, disease predictions, outcome predictions, OCR findings, emergency alerts, and treatment recommendations together before documenting your plan."
    if user.get("role") == "admin" and any(term in text for term in ["system", "usage", "help", "resource"]):
        return navigation_help(message, "admin")
    if "next" in text:
        return "A good next step is to review your latest prediction, check outcome risk, generate treatment recommendations, and book or follow up with a doctor if risk is Medium or High."

    return navigation_help(message, user.get("role", "")) + "\n\n" + DISCLAIMER


def openai_response(message: str, user: dict[str, str]) -> str | None:
    """Generate a response with OpenAI when configured."""
    if not os.getenv("OPENAI_API_KEY"):
        return None
    try:
        from openai import OpenAI
    except ImportError:
        return None

    context = latest_user_records(user)
    system_prompt = (
        "You are a healthcare system assistant. Provide concise, role-aware guidance. "
        "Do not diagnose. Include safety guidance for emergencies. "
        f"User role: {user.get('role')}. Context summary: {context}"
    )
    client = OpenAI()
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini"),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": message},
        ],
        temperature=0.2,
    )
    return response.choices[0].message.content


def get_response(message: str, user: dict[str, str], mode: str = "Rule-Based Mode") -> tuple[str, str]:
    """Return chatbot response text and mode used."""
    requested_openai = mode == "OpenAI API Mode"
    if requested_openai:
        try:
            response = openai_response(message, user)
        except Exception as exc:
            response = f"OpenAI API mode is unavailable right now, so I used rule-based guidance instead. Details: {exc}"
            return response + "\n\n" + rule_based_response(message, user), "Rule-Based Mode"
        if response:
            return response, "OpenAI API Mode"

    return rule_based_response(message, user), "Rule-Based Mode"
