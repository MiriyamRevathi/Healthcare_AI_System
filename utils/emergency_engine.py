"""Emergency alert detection and management helpers."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4

from utils.storage import load_json, save_json


ALERT_LEVELS = ["Low", "Medium", "High", "Critical"]
ALERT_STATUSES = ["Active", "Resolved"]
DEFAULT_ACTIONS = [
    "Alert Doctor",
    "Alert Nurse",
    "Alert Admin",
    "Emergency Contact Notification (simulated)",
]


def utc_now() -> str:
    """Return an ISO UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def load_alerts() -> list[dict[str, object]]:
    """Load emergency alerts."""
    return load_json("emergency_alerts.json", default=[])


def save_alerts(alerts: list[dict[str, object]]) -> None:
    """Persist emergency alerts."""
    save_json("emergency_alerts.json", alerts)


def create_alert(
    patient_user_id: str,
    patient_name: str,
    trigger: str,
    level: str,
    message: str,
    source: str,
    created_by: dict[str, str],
    actions: list[str] | None = None,
) -> dict[str, object]:
    """Create and persist an emergency alert."""
    alert = {
        "id": str(uuid4()),
        "patient_user_id": patient_user_id,
        "patient_name": patient_name,
        "trigger": trigger,
        "level": level if level in ALERT_LEVELS else "Medium",
        "message": message,
        "source": source,
        "actions": actions or list(DEFAULT_ACTIONS),
        "status": "Active",
        "created_at": utc_now(),
        "created_by": created_by.get("id", ""),
        "created_by_name": created_by.get("name", ""),
        "created_by_role": created_by.get("role", ""),
        "resolved_at": "",
        "resolved_by": "",
        "resolved_by_name": "",
        "resolution_notes": "",
    }
    alerts = load_alerts()
    alerts.append(alert)
    save_alerts(alerts)
    return alert


def resolve_alert(alert_id: str, user: dict[str, str], resolution_notes: str = "") -> dict[str, object]:
    """Resolve an active emergency alert."""
    if user.get("role") not in {"doctor", "admin"}:
        raise PermissionError("Only doctors and admins can resolve alerts.")

    alerts = load_alerts()
    resolved: dict[str, object] | None = None
    for alert in alerts:
        if alert.get("id") != alert_id:
            continue
        alert["status"] = "Resolved"
        alert["resolved_at"] = utc_now()
        alert["resolved_by"] = user.get("id", "")
        alert["resolved_by_name"] = user.get("name", "")
        alert["resolution_notes"] = resolution_notes.strip()
        resolved = alert
        break

    if resolved is None:
        raise ValueError("Alert not found.")
    save_alerts(alerts)
    return resolved


def get_active_alerts(user: dict[str, str] | None = None) -> list[dict[str, object]]:
    """Return active alerts, optionally filtered by user role."""
    alerts = [alert for alert in load_alerts() if alert.get("status") == "Active"]
    if not user:
        return alerts
    if user.get("role") == "patient":
        return [alert for alert in alerts if alert.get("patient_user_id") == user.get("id")]
    if user.get("role") in {"doctor", "admin"}:
        return alerts
    return []


def visible_alerts(user: dict[str, str]) -> list[dict[str, object]]:
    """Return all alerts visible to a role."""
    alerts = load_alerts()
    if user.get("role") == "patient":
        return [alert for alert in alerts if alert.get("patient_user_id") == user.get("id")]
    if user.get("role") in {"doctor", "admin"}:
        return alerts
    return []


def get_alert_statistics(user: dict[str, str] | None = None) -> dict[str, object]:
    """Return alert counts and chart-friendly trend metrics."""
    alerts = visible_alerts(user) if user else load_alerts()
    by_level = Counter(str(alert.get("level", "Unknown")) for alert in alerts)
    by_status = Counter(str(alert.get("status", "Unknown")) for alert in alerts)
    critical_trends = Counter(
        str(alert.get("created_at", ""))[:10]
        for alert in alerts
        if alert.get("level") == "Critical" and alert.get("created_at")
    )
    total = len(alerts)
    resolved = by_status.get("Resolved", 0)
    return {
        "total_alerts": total,
        "active_alerts": by_status.get("Active", 0),
        "resolved_alerts": resolved,
        "critical_alerts": by_level.get("Critical", 0),
        "resolution_rate": round((resolved / total) * 100, 2) if total else 0,
        "by_level": dict(by_level),
        "by_status": dict(by_status),
        "critical_trends": [{"Date": key, "Critical Alerts": value} for key, value in sorted(critical_trends.items())],
    }


def evaluate_vitals(
    oxygen_saturation: float,
    heart_rate: int,
    systolic_bp: int,
    diastolic_bp: int,
) -> list[dict[str, str]]:
    """Detect emergency triggers from vital signs."""
    triggers: list[dict[str, str]] = []
    if oxygen_saturation < 90:
        triggers.append(
            {
                "trigger": "Oxygen Saturation < 90%",
                "level": "Critical",
                "message": f"Oxygen saturation is {oxygen_saturation}%, below the emergency threshold.",
            }
        )
    if heart_rate > 130:
        triggers.append(
            {
                "trigger": "Heart Rate > 130",
                "level": "High",
                "message": f"Heart rate is {heart_rate} bpm, above the high-risk threshold.",
            }
        )
    if heart_rate < 40:
        triggers.append(
            {
                "trigger": "Heart Rate < 40",
                "level": "Critical",
                "message": f"Heart rate is {heart_rate} bpm, below the critical threshold.",
            }
        )
    if systolic_bp >= 180 or diastolic_bp >= 120:
        triggers.append(
            {
                "trigger": "Blood Pressure > Critical Threshold",
                "level": "Critical",
                "message": f"Blood pressure is {systolic_bp}/{diastolic_bp}, above the critical threshold.",
            }
        )
    if systolic_bp < 90 or diastolic_bp < 60:
        triggers.append(
            {
                "trigger": "Blood Pressure < Critical Threshold",
                "level": "High",
                "message": f"Blood pressure is {systolic_bp}/{diastolic_bp}, below the low-pressure threshold.",
            }
        )
    return triggers


def create_vital_alerts(
    patient_user_id: str,
    patient_name: str,
    oxygen_saturation: float,
    heart_rate: int,
    systolic_bp: int,
    diastolic_bp: int,
    user: dict[str, str],
) -> list[dict[str, object]]:
    """Create alerts from vital sign triggers."""
    created = []
    for trigger in evaluate_vitals(oxygen_saturation, heart_rate, systolic_bp, diastolic_bp):
        created.append(
            create_alert(
                patient_user_id=patient_user_id,
                patient_name=patient_name,
                trigger=trigger["trigger"],
                level=trigger["level"],
                message=trigger["message"],
                source="Vitals",
                created_by=user,
            )
        )
    return created


def generate_alerts_from_outcomes(user: dict[str, str]) -> list[dict[str, object]]:
    """Create active emergency alerts from high-risk outcome predictions."""
    created = []
    outcomes = load_json("outcomes.json", default=[])
    existing_keys = {
        (alert.get("patient_user_id"), alert.get("source"), alert.get("trigger"))
        for alert in get_active_alerts()
    }
    for outcome in outcomes:
        result = outcome.get("result", {})
        patient_id = str(outcome.get("created_by", ""))
        patient_name = str(outcome.get("created_by_name", "Patient"))
        if float(result.get("readmission_risk", 0) or 0) >= 85:
            key = (patient_id, "Outcome Prediction", "High Mortality Risk from Outcome Prediction")
            if key not in existing_keys:
                created.append(
                    create_alert(
                        patient_id,
                        patient_name,
                        "High Mortality Risk from Outcome Prediction",
                        "Critical",
                        "Outcome prediction indicates very high readmission or mortality proxy risk.",
                        "Outcome Prediction",
                        user,
                    )
                )
        if result.get("icu_requirement") == "Yes":
            key = (patient_id, "Outcome Prediction", "ICU Requirement Predicted")
            if key not in existing_keys:
                created.append(
                    create_alert(
                        patient_id,
                        patient_name,
                        "ICU Requirement Predicted",
                        "High",
                        "Outcome prediction indicates ICU care may be required.",
                        "Outcome Prediction",
                        user,
                    )
                )
    return created


def generate_alerts_from_ocr(user: dict[str, str]) -> list[dict[str, object]]:
    """Create alerts from critical OCR report findings."""
    created = []
    reports = load_json("report_analysis.json", default=[])
    existing_keys = {
        (alert.get("patient_user_id"), alert.get("source"), alert.get("trigger"), alert.get("message"))
        for alert in get_active_alerts()
    }
    for report in reports:
        analysis = report.get("analysis", {})
        if analysis.get("overall_status") != "Critical":
            continue
        patient_id = str(report.get("uploaded_by", ""))
        patient_name = str(report.get("uploaded_by_name", "Patient"))
        alerts = analysis.get("risk_alerts", []) or ["Critical OCR Report Findings"]
        for alert_message in alerts:
            key = (patient_id, "OCR Report Analysis", "Critical OCR Report Findings", str(alert_message))
            if key in existing_keys:
                continue
            created.append(
                create_alert(
                    patient_id,
                    patient_name,
                    "Critical OCR Report Findings",
                    "Critical",
                    str(alert_message),
                    "OCR Report Analysis",
                    user,
                )
            )
    return created
