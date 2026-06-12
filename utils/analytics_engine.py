"""Centralized analytics aggregation for the healthcare system."""

from __future__ import annotations

from collections import Counter

from utils.bed_manager import get_bed_statistics
from utils.resource_manager import resource_metrics
from utils.staff_scheduler import get_staff_statistics
from utils.storage import load_json


def role_filter(records: list[dict[str, object]], user: dict[str, str], owner_key: str) -> list[dict[str, object]]:
    """Filter records for patient-only views."""
    if user.get("role") == "patient":
        return [record for record in records if record.get(owner_key) == user.get("id")]
    return records


def aggregate_patient_metrics(user: dict[str, str]) -> dict[str, object]:
    """Aggregate patient, doctor, and appointment metrics."""
    patients = load_json("patients.json", default=[])
    doctors = load_json("doctors.json", default=[])
    appointments = load_json("appointments.json", default=[])

    visible_patients = role_filter(patients, user, "user_id")
    if user.get("role") == "patient":
        visible_appointments = [item for item in appointments if item.get("patient_user_id") == user.get("id")]
    elif user.get("role") == "doctor":
        visible_appointments = [item for item in appointments if item.get("doctor_user_id") == user.get("id")]
    else:
        visible_appointments = appointments

    appointment_status = Counter(str(item.get("status", "Unknown")) for item in visible_appointments)
    appointment_trends = Counter(str(item.get("appointment_date", "")) for item in visible_appointments if item.get("appointment_date"))

    return {
        "total_patients": len(visible_patients) if user.get("role") == "patient" else len(patients),
        "assigned_patients": len({item.get("patient_user_id") for item in visible_appointments if item.get("patient_user_id")}),
        "total_doctors": len(doctors),
        "total_appointments": len(visible_appointments),
        "appointment_status": dict(appointment_status),
        "appointment_trends": [{"Date": key, "Appointments": value} for key, value in sorted(appointment_trends.items())],
        "patients": visible_patients,
        "appointments": visible_appointments,
    }


def aggregate_prediction_metrics(user: dict[str, str]) -> dict[str, object]:
    """Aggregate disease predictions, outcomes, recommendations, and report analysis."""
    predictions = [
        item
        for item in load_json("predictions.json", default=[])
        if item.get("prediction_type") == "disease_risk"
    ]
    outcomes = load_json("outcomes.json", default=[])
    recommendations = load_json("treatment_recommendations.json", default=[])
    reports = load_json("report_analysis.json", default=[])

    if user.get("role") == "patient":
        predictions = [item for item in predictions if item.get("created_by") == user.get("id")]
        outcomes = [item for item in outcomes if item.get("created_by") == user.get("id")]
        recommendations = [item for item in recommendations if item.get("patient_user_id") == user.get("id")]
        reports = [item for item in reports if item.get("uploaded_by") == user.get("id")]

    disease_distribution: Counter[str] = Counter()
    risk_distribution: Counter[str] = Counter()
    for prediction in predictions:
        for result in prediction.get("results", []):
            disease_distribution[str(result.get("predicted_disease", "Unknown"))] += 1
            risk_distribution[str(result.get("risk_level", "Unknown"))] += 1

    recovery_trends = [
        {
            "Date": item.get("created_at"),
            "Patient": item.get("created_by_name"),
            "Recovery Probability": item.get("result", {}).get("recovery_probability", 0),
            "Readmission Risk": item.get("result", {}).get("readmission_risk", 0),
        }
        for item in outcomes
    ]
    treatment_trends = Counter(str(item.get("disease", "Unknown")) for item in recommendations)
    report_status = Counter(str(item.get("analysis", {}).get("overall_status", "Unknown")) for item in reports)

    return {
        "total_predictions": len(predictions),
        "total_outcomes": len(outcomes),
        "total_recommendations": len(recommendations),
        "total_reports": len(reports),
        "disease_distribution": dict(disease_distribution),
        "risk_distribution": dict(risk_distribution),
        "recovery_trends": recovery_trends,
        "treatment_trends": [{"Disease": key, "Recommendations": value} for key, value in treatment_trends.items()],
        "report_status": dict(report_status),
        "predictions": predictions,
        "outcomes": outcomes,
        "recommendations": recommendations,
        "reports": reports,
    }


def aggregate_resource_metrics(user: dict[str, str]) -> dict[str, object]:
    """Aggregate resource utilization metrics."""
    metrics = resource_metrics()
    resources = load_json("resources.json", default={})
    resource_rows = resources.get("resources", []) if isinstance(resources, dict) else []
    return {"metrics": metrics, "resources": resource_rows}


def aggregate_staff_metrics(user: dict[str, str]) -> dict[str, object]:
    """Aggregate staff scheduling metrics."""
    stats = get_staff_statistics()
    staff_store = load_json("staff.json", default={})
    shifts = staff_store.get("shifts", []) if isinstance(staff_store, dict) else []
    if user.get("role") == "doctor":
        shifts = [
            shift
            for shift in shifts
            if shift.get("assigned_by") == user.get("id")
            or shift.get("staff_name") == user.get("name")
            or shift.get("staff_type") == "Doctors"
        ]
    return {"statistics": stats, "shifts": shifts}


def aggregate_bed_metrics(user: dict[str, str]) -> dict[str, object]:
    """Aggregate bed occupancy metrics."""
    stats = get_bed_statistics()
    bed_store = load_json("beds.json", default={})
    beds = bed_store.get("beds", []) if isinstance(bed_store, dict) else []
    if user.get("role") == "patient":
        beds = [bed for bed in beds if bed.get("assigned_patient_id") == user.get("id")]
    return {"statistics": stats, "beds": beds}


def dashboard_export_rows(user: dict[str, str]) -> list[dict[str, object]]:
    """Return flat dashboard rows suitable for CSV export."""
    patient = aggregate_patient_metrics(user)
    prediction = aggregate_prediction_metrics(user)
    resource = aggregate_resource_metrics(user)
    bed = aggregate_bed_metrics(user)
    staff = aggregate_staff_metrics(user)
    return [
        {"Metric": "Total Patients", "Value": patient["total_patients"]},
        {"Metric": "Assigned Patients", "Value": patient["assigned_patients"]},
        {"Metric": "Total Doctors", "Value": patient["total_doctors"]},
        {"Metric": "Total Appointments", "Value": patient["total_appointments"]},
        {"Metric": "Disease Predictions", "Value": prediction["total_predictions"]},
        {"Metric": "Outcome Predictions", "Value": prediction["total_outcomes"]},
        {"Metric": "Treatment Recommendations", "Value": prediction["total_recommendations"]},
        {"Metric": "Medical Reports", "Value": prediction["total_reports"]},
        {"Metric": "Resource Utilization", "Value": resource["metrics"].get("utilization_percent", 0)},
        {"Metric": "Bed Occupancy", "Value": bed["statistics"].get("occupancy_percent", 0)},
        {"Metric": "Active Staff", "Value": staff["statistics"].get("active_staff", 0)},
    ]
