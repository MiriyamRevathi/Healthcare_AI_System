"""Patient record management helpers backed by patients.json."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from utils.constants import REPORTS_DIR
from utils.storage import load_json, save_json


GENDERS = ["Prefer not to say", "Female", "Male", "Other"]
BLOOD_GROUPS = ["Unknown", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
REPORT_TYPES = ["Blood Test Reports", "X-Ray Reports", "MRI Reports", "PDF Reports"]
PATIENT_LIMITED_FIELDS = {
    "full_name",
    "age",
    "gender",
    "height_cm",
    "weight_kg",
    "blood_group",
    "allergies",
    "insurance_details",
    "emergency_contact",
    "current_medications",
}
CLINICAL_FIELDS = {"doctor_notes", "treatment_recommendations"}


def utc_now() -> str:
    """Return an ISO-formatted UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def empty_patient_record(user: dict[str, str] | None = None) -> dict[str, object]:
    """Return a complete patient record with production-friendly defaults."""
    user_id = user.get("id") if user else ""
    user_name = user.get("name") if user else ""
    return {
        "id": str(uuid4()),
        "user_id": user_id,
        "full_name": user_name or "",
        "age": 0,
        "gender": "Prefer not to say",
        "height_cm": 0.0,
        "weight_kg": 0.0,
        "blood_group": "Unknown",
        "allergies": "",
        "medical_conditions": "",
        "family_history": "",
        "insurance_details": "",
        "emergency_contact": "",
        "previous_treatments": "",
        "current_medications": "",
        "notes": "",
        "doctor_notes": "",
        "treatment_recommendations": "",
        "reports": [],
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }


def normalize_patient_record(record: dict[str, object]) -> dict[str, object]:
    """Normalize legacy or partial patient records to the current schema."""
    normalized = empty_patient_record()
    normalized.update(record)
    normalized["id"] = str(record.get("id") or uuid4())
    normalized["full_name"] = str(record.get("full_name") or record.get("name") or "")
    normalized["user_id"] = str(record.get("user_id") or "")
    normalized["age"] = int(record.get("age") or 0)
    normalized["gender"] = normalized["gender"] if normalized["gender"] in GENDERS else "Prefer not to say"
    normalized["height_cm"] = float(record.get("height_cm") or record.get("height") or 0)
    normalized["weight_kg"] = float(record.get("weight_kg") or record.get("weight") or 0)
    normalized["blood_group"] = normalized["blood_group"] if normalized["blood_group"] in BLOOD_GROUPS else "Unknown"
    normalized["reports"] = record.get("reports") if isinstance(record.get("reports"), list) else []
    return normalized


def load_patients() -> list[dict[str, object]]:
    """Load all patient records."""
    return [normalize_patient_record(record) for record in load_json("patients.json", default=[])]


def save_patients(records: list[dict[str, object]]) -> None:
    """Persist all patient records."""
    save_json("patients.json", records)


def get_patient(record_id: str) -> dict[str, object] | None:
    """Return a single patient record by id."""
    return next((record for record in load_patients() if record.get("id") == record_id), None)


def get_patient_for_user(user_id: str) -> dict[str, object] | None:
    """Return a patient record owned by an authenticated patient user."""
    return next((record for record in load_patients() if record.get("user_id") == user_id), None)


def visible_patients(user: dict[str, str]) -> list[dict[str, object]]:
    """Return records visible to the current role."""
    records = load_patients()
    if user.get("role") == "patient":
        return [record for record in records if record.get("user_id") == user.get("id")]
    if user.get("role") in {"doctor", "admin"}:
        return records
    return []


def can_create_patient(user: dict[str, str]) -> bool:
    """Return whether the role can create a patient record."""
    return user.get("role") in {"patient", "doctor", "admin"}


def can_delete_patient(user: dict[str, str]) -> bool:
    """Return whether the role can delete a patient record."""
    return user.get("role") == "admin"


def editable_fields_for_role(role: str) -> set[str]:
    """Return fields editable by a role."""
    if role == "admin":
        return set(empty_patient_record().keys()) - {"id", "created_at", "updated_at"}
    if role == "doctor":
        return CLINICAL_FIELDS
    if role == "patient":
        return PATIENT_LIMITED_FIELDS
    return set()


def create_patient_record(payload: dict[str, object]) -> dict[str, object]:
    """Create and persist a complete patient record."""
    record = empty_patient_record()
    record.update(payload)
    record["id"] = str(payload.get("id") or uuid4())
    record["created_at"] = utc_now()
    record["updated_at"] = utc_now()

    records = load_patients()
    records.append(normalize_patient_record(record))
    save_patients(records)
    return record


def update_patient_record(record_id: str, updates: dict[str, object], user: dict[str, str]) -> dict[str, object]:
    """Update a patient record according to role permissions."""
    records = load_patients()
    allowed_fields = editable_fields_for_role(user.get("role", ""))
    updated_record: dict[str, object] | None = None

    for record in records:
        if record.get("id") != record_id:
            continue
        if user.get("role") == "patient" and record.get("user_id") != user.get("id"):
            raise PermissionError("Patients can only update their own record.")

        for field, value in updates.items():
            if field in allowed_fields:
                record[field] = value
        record["updated_at"] = utc_now()
        updated_record = record
        break

    if updated_record is None:
        raise ValueError("Patient record not found.")

    save_patients(records)
    return updated_record


def delete_patient_record(record_id: str, user: dict[str, str]) -> None:
    """Delete a patient record when the current role has full access."""
    if not can_delete_patient(user):
        raise PermissionError("Only admins can delete patient records.")

    records = load_patients()
    remaining = [record for record in records if record.get("id") != record_id]
    if len(remaining) == len(records):
        raise ValueError("Patient record not found.")
    save_patients(remaining)


def filter_patients(
    records: list[dict[str, object]],
    search: str = "",
    gender: str = "All",
    blood_group: str = "All",
) -> list[dict[str, object]]:
    """Filter patients by search text, gender, and blood group."""
    search_text = search.strip().lower()
    filtered = records
    if search_text:
        filtered = [
            record
            for record in filtered
            if search_text in str(record.get("full_name", "")).lower()
            or search_text in str(record.get("medical_conditions", "")).lower()
            or search_text in str(record.get("blood_group", "")).lower()
        ]
    if gender != "All":
        filtered = [record for record in filtered if record.get("gender") == gender]
    if blood_group != "All":
        filtered = [record for record in filtered if record.get("blood_group") == blood_group]
    return filtered


def patient_statistics(records: list[dict[str, object]]) -> dict[str, int | float]:
    """Return dashboard statistics for patient records."""
    total = len(records)
    average_age = round(sum(int(record.get("age") or 0) for record in records) / total, 1) if total else 0
    with_allergies = sum(1 for record in records if str(record.get("allergies", "")).strip())
    with_reports = sum(1 for record in records if record.get("reports"))
    return {
        "total": total,
        "average_age": average_age,
        "with_allergies": with_allergies,
        "with_reports": with_reports,
    }


def safe_filename(filename: str) -> str:
    """Return a conservative filename suitable for local report storage."""
    stem = Path(filename).stem
    suffix = Path(filename).suffix.lower()
    clean_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "report"
    return f"{clean_stem}{suffix}"


def save_uploaded_report(uploaded_file: object, patient_id: str, report_type: str) -> dict[str, str]:
    """Save an uploaded report file and return metadata for patients.json."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = safe_filename(getattr(uploaded_file, "name", "report"))
    stored_name = f"{patient_id}_{uuid4().hex}_{filename}"
    destination = REPORTS_DIR / stored_name

    with destination.open("wb") as file:
        file.write(uploaded_file.getbuffer())

    return {
        "id": str(uuid4()),
        "report_type": report_type,
        "original_filename": filename,
        "stored_filename": stored_name,
        "path": str(Path("reports") / stored_name),
        "uploaded_at": utc_now(),
    }
