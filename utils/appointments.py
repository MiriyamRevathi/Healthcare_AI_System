"""Doctor profile and appointment scheduling helpers."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timezone
from uuid import uuid4

from utils.storage import load_json, save_json


WEEK_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DEFAULT_TIME_SLOTS = [
    "09:00-09:30",
    "09:30-10:00",
    "10:00-10:30",
    "10:30-11:00",
    "11:00-11:30",
    "14:00-14:30",
    "14:30-15:00",
    "15:00-15:30",
    "15:30-16:00",
]
APPOINTMENT_STATUSES = ["Pending", "Approved", "Rejected", "Completed", "Cancelled"]


def utc_now() -> str:
    """Return a UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def empty_doctor_profile(user: dict[str, str] | None = None) -> dict[str, object]:
    """Return a complete doctor profile shape."""
    return {
        "id": str(uuid4()),
        "doctor_id": f"DOC-{uuid4().hex[:8].upper()}",
        "user_id": user.get("id", "") if user else "",
        "full_name": user.get("name", "") if user else "",
        "specialization": "",
        "department": "",
        "qualification": "",
        "experience_years": 0,
        "available_days": [],
        "available_time_slots": [],
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }


def normalize_doctor(profile: dict[str, object]) -> dict[str, object]:
    """Normalize partial doctor profile data."""
    normalized = empty_doctor_profile()
    normalized.update(profile)
    normalized["id"] = str(profile.get("id") or uuid4())
    normalized["doctor_id"] = str(profile.get("doctor_id") or f"DOC-{uuid4().hex[:8].upper()}")
    normalized["experience_years"] = int(profile.get("experience_years") or 0)
    normalized["available_days"] = profile.get("available_days") if isinstance(profile.get("available_days"), list) else []
    normalized["available_time_slots"] = (
        profile.get("available_time_slots") if isinstance(profile.get("available_time_slots"), list) else []
    )
    return normalized


def load_doctors() -> list[dict[str, object]]:
    """Load all doctor profiles."""
    return [normalize_doctor(profile) for profile in load_json("doctors.json", default=[])]


def save_doctors(profiles: list[dict[str, object]]) -> None:
    """Persist doctor profiles."""
    save_json("doctors.json", profiles)


def get_doctor_by_user(user_id: str) -> dict[str, object] | None:
    """Return a doctor profile linked to a user account."""
    return next((profile for profile in load_doctors() if profile.get("user_id") == user_id), None)


def get_doctor(doctor_id: str) -> dict[str, object] | None:
    """Return a doctor profile by internal id."""
    return next((profile for profile in load_doctors() if profile.get("id") == doctor_id), None)


def upsert_doctor_profile(user: dict[str, str], payload: dict[str, object]) -> dict[str, object]:
    """Create or update the current doctor's profile."""
    profiles = load_doctors()
    existing = get_doctor_by_user(user["id"])
    profile = normalize_doctor(existing or empty_doctor_profile(user))
    profile.update(payload)
    profile["user_id"] = user["id"]
    profile["updated_at"] = utc_now()

    profiles = [item for item in profiles if item.get("user_id") != user["id"]]
    profiles.append(profile)
    save_doctors(profiles)
    return profile


def update_doctor_profile(profile_id: str, payload: dict[str, object], user: dict[str, str]) -> dict[str, object]:
    """Update a doctor profile as the owner doctor or as an admin."""
    profiles = load_doctors()
    updated_profile: dict[str, object] | None = None

    for profile in profiles:
        if profile.get("id") != profile_id:
            continue
        if user.get("role") != "admin" and profile.get("user_id") != user.get("id"):
            raise PermissionError("You can update only your own doctor profile.")
        profile.update(payload)
        profile["updated_at"] = utc_now()
        updated_profile = profile
        break

    if updated_profile is None:
        raise ValueError("Doctor profile not found.")

    save_doctors(profiles)
    return updated_profile


def available_doctors_for_day(day_name: str) -> list[dict[str, object]]:
    """Return doctors available on a given weekday."""
    return [profile for profile in load_doctors() if day_name in profile.get("available_days", [])]


def empty_appointment() -> dict[str, object]:
    """Return a complete appointment shape."""
    return {
        "id": str(uuid4()),
        "patient_user_id": "",
        "patient_name": "",
        "doctor_profile_id": "",
        "doctor_user_id": "",
        "doctor_name": "",
        "specialization": "",
        "appointment_date": "",
        "time_slot": "",
        "reason": "",
        "status": "Pending",
        "rejection_reason": "",
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }


def normalize_appointment(appointment: dict[str, object]) -> dict[str, object]:
    """Normalize partial appointment records."""
    normalized = empty_appointment()
    normalized.update(appointment)
    normalized["id"] = str(appointment.get("id") or uuid4())
    normalized["status"] = str(appointment.get("status") or "Pending")
    if normalized["status"] not in APPOINTMENT_STATUSES:
        normalized["status"] = "Pending"
    return normalized


def load_appointments() -> list[dict[str, object]]:
    """Load appointments."""
    return [normalize_appointment(item) for item in load_json("appointments.json", default=[])]


def save_appointments(appointments: list[dict[str, object]]) -> None:
    """Persist appointments."""
    save_json("appointments.json", appointments)


def visible_appointments(user: dict[str, str]) -> list[dict[str, object]]:
    """Return appointments visible to the current role."""
    appointments = load_appointments()
    if user.get("role") == "patient":
        return [item for item in appointments if item.get("patient_user_id") == user.get("id")]
    if user.get("role") == "doctor":
        return [item for item in appointments if item.get("doctor_user_id") == user.get("id")]
    if user.get("role") == "admin":
        return appointments
    return []


def booked_slots(doctor_profile_id: str, appointment_date: str) -> set[str]:
    """Return unavailable slots for a doctor/date."""
    unavailable_statuses = {"Pending", "Approved", "Completed"}
    return {
        str(item.get("time_slot"))
        for item in load_appointments()
        if item.get("doctor_profile_id") == doctor_profile_id
        and item.get("appointment_date") == appointment_date
        and item.get("status") in unavailable_statuses
    }


def available_slots(doctor: dict[str, object], appointment_date: date) -> list[str]:
    """Return available slots for a doctor on a selected date."""
    day_name = appointment_date.strftime("%A")
    if day_name not in doctor.get("available_days", []):
        return []
    taken = booked_slots(str(doctor["id"]), appointment_date.isoformat())
    return [slot for slot in doctor.get("available_time_slots", []) if slot not in taken]


def create_appointment(
    user: dict[str, str],
    doctor: dict[str, object],
    appointment_date: date,
    time_slot: str,
    reason: str,
) -> dict[str, object]:
    """Create a pending appointment."""
    if time_slot not in available_slots(doctor, appointment_date):
        raise ValueError("Selected slot is no longer available.")

    appointment = empty_appointment()
    appointment.update(
        {
            "patient_user_id": user["id"],
            "patient_name": user.get("name", ""),
            "doctor_profile_id": doctor["id"],
            "doctor_user_id": doctor.get("user_id", ""),
            "doctor_name": doctor.get("full_name", ""),
            "specialization": doctor.get("specialization", ""),
            "appointment_date": appointment_date.isoformat(),
            "time_slot": time_slot,
            "reason": reason.strip(),
        }
    )
    appointments = load_appointments()
    appointments.append(appointment)
    save_appointments(appointments)
    return appointment


def update_appointment(appointment_id: str, updates: dict[str, object], user: dict[str, str]) -> dict[str, object]:
    """Update appointment fields according to role permissions."""
    appointments = load_appointments()
    updated: dict[str, object] | None = None

    for appointment in appointments:
        if appointment.get("id") != appointment_id:
            continue

        role = user.get("role")
        if role == "patient" and appointment.get("patient_user_id") != user.get("id"):
            raise PermissionError("Patients can update only their own appointments.")
        if role == "doctor" and appointment.get("doctor_user_id") != user.get("id"):
            raise PermissionError("Doctors can manage only their own appointments.")

        allowed = {
            "patient": {"appointment_date", "time_slot", "status"},
            "doctor": {"status", "rejection_reason"},
            "admin": set(empty_appointment().keys()) - {"id", "created_at"},
        }.get(role, set())

        for key, value in updates.items():
            if key in allowed:
                appointment[key] = value
        appointment["updated_at"] = utc_now()
        updated = appointment
        break

    if updated is None:
        raise ValueError("Appointment not found.")

    save_appointments(appointments)
    return updated


def delete_appointment(appointment_id: str, user: dict[str, str]) -> None:
    """Delete an appointment when the current role is admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can delete appointments.")
    appointments = load_appointments()
    remaining = [item for item in appointments if item.get("id") != appointment_id]
    if len(remaining) == len(appointments):
        raise ValueError("Appointment not found.")
    save_appointments(remaining)


def appointment_metrics() -> dict[str, int]:
    """Return dashboard metrics."""
    today_name = date.today().strftime("%A")
    doctors = load_doctors()
    appointments = load_appointments()
    return {
        "total_doctors": len(doctors),
        "available_doctors_today": len([doctor for doctor in doctors if today_name in doctor.get("available_days", [])]),
        "total_appointments": len(appointments),
        "pending_appointments": len([item for item in appointments if item.get("status") == "Pending"]),
        "completed_appointments": len([item for item in appointments if item.get("status") == "Completed"]),
    }


def trend_counts(appointments: list[dict[str, object]]) -> list[dict[str, object]]:
    """Return appointment counts grouped by date."""
    counter = Counter(str(item.get("appointment_date")) for item in appointments if item.get("appointment_date"))
    return [{"appointment_date": key, "count": value} for key, value in sorted(counter.items())]


def workload_counts(appointments: list[dict[str, object]]) -> list[dict[str, object]]:
    """Return appointment counts grouped by doctor."""
    counter = Counter(str(item.get("doctor_name") or "Unassigned") for item in appointments)
    return [{"doctor_name": key, "appointments": value} for key, value in counter.most_common()]
