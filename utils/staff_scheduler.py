"""Staff scheduling and optimization helpers backed by staff.json."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from utils.bed_manager import get_bed_statistics
from utils.resource_manager import resource_metrics
from utils.storage import load_json, save_json


STAFF_TYPES = ["Doctors", "Nurses", "Technicians", "Support Staff"]
DEPARTMENTS = ["Cardiology", "Neurology", "General Medicine", "ICU", "Emergency", "Radiology"]
SHIFT_TYPES = ["Morning", "Afternoon", "Night", "On Call"]


def utc_now() -> str:
    """Return an ISO UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def default_store() -> dict[str, list[dict[str, object]] | list[str]]:
    """Return the default staff scheduling store."""
    return {"staff": [], "shifts": [], "departments": list(DEPARTMENTS), "transactions": []}


def load_staff_store() -> dict[str, object]:
    """Load staff scheduling data."""
    raw = load_json("staff.json", default=default_store())
    if not isinstance(raw, dict):
        return default_store()
    return {
        "staff": list(raw.get("staff", [])),
        "shifts": list(raw.get("shifts", [])),
        "departments": list(raw.get("departments", DEPARTMENTS)),
        "transactions": list(raw.get("transactions", [])),
    }


def save_staff_store(store: dict[str, object]) -> None:
    """Persist staff scheduling data."""
    save_json("staff.json", store)


def transaction(action: str, user: dict[str, str], details: dict[str, object] | None = None) -> dict[str, object]:
    """Create an audit transaction."""
    return {
        "id": str(uuid4()),
        "action": action,
        "created_at": utc_now(),
        "created_by": user.get("id", ""),
        "created_by_name": user.get("name", ""),
        "created_by_role": user.get("role", ""),
        "details": details or {},
    }


def add_staff(
    full_name: str,
    staff_type: str,
    department: str,
    qualification: str,
    phone: str,
    email: str,
    linked_user_id: str,
    user: dict[str, str],
) -> dict[str, object]:
    """Add a staff member as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can add staff.")
    store = load_staff_store()
    staff = {
        "id": str(uuid4()),
        "full_name": full_name.strip(),
        "staff_type": staff_type,
        "department": department,
        "qualification": qualification.strip(),
        "phone": phone.strip(),
        "email": email.strip().lower(),
        "linked_user_id": linked_user_id.strip(),
        "status": "Active",
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }
    store["staff"].append(staff)
    store["transactions"].append(transaction("Add Staff", user, {"staff_id": staff["id"]}))
    save_staff_store(store)
    return staff


def update_staff(
    staff_id: str,
    full_name: str,
    staff_type: str,
    department: str,
    qualification: str,
    phone: str,
    email: str,
    linked_user_id: str,
    status: str,
    user: dict[str, str],
) -> dict[str, object]:
    """Update a staff member as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can update staff.")
    store = load_staff_store()
    updated: dict[str, object] | None = None
    for staff in store["staff"]:
        if staff.get("id") != staff_id:
            continue
        staff.update(
            {
                "full_name": full_name.strip(),
                "staff_type": staff_type,
                "department": department,
                "qualification": qualification.strip(),
                "phone": phone.strip(),
                "email": email.strip().lower(),
                "linked_user_id": linked_user_id.strip(),
                "status": status,
                "updated_at": utc_now(),
            }
        )
        updated = staff
        break
    if updated is None:
        raise ValueError("Staff member not found.")
    store["transactions"].append(transaction("Update Staff", user, {"staff_id": staff_id}))
    save_staff_store(store)
    return updated


def delete_staff(staff_id: str, user: dict[str, str]) -> None:
    """Delete a staff member and related shifts as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can delete staff.")
    store = load_staff_store()
    if not any(staff.get("id") == staff_id for staff in store["staff"]):
        raise ValueError("Staff member not found.")
    store["staff"] = [staff for staff in store["staff"] if staff.get("id") != staff_id]
    store["shifts"] = [shift for shift in store["shifts"] if shift.get("staff_id") != staff_id]
    store["transactions"].append(transaction("Delete Staff", user, {"staff_id": staff_id}))
    save_staff_store(store)


def assign_shift(
    staff_id: str,
    shift_date: str,
    shift_type: str,
    start_time: str,
    end_time: str,
    department: str,
    notes: str,
    user: dict[str, str],
) -> dict[str, object]:
    """Assign a shift to a staff member as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can assign shifts.")
    store = load_staff_store()
    staff = next((item for item in store["staff"] if item.get("id") == staff_id), None)
    if staff is None:
        raise ValueError("Staff member not found.")
    shift = {
        "id": str(uuid4()),
        "staff_id": staff_id,
        "staff_name": staff.get("full_name", ""),
        "staff_type": staff.get("staff_type", ""),
        "department": department,
        "shift_date": shift_date,
        "shift_type": shift_type,
        "start_time": start_time,
        "end_time": end_time,
        "notes": notes.strip(),
        "assigned_at": utc_now(),
        "assigned_by": user.get("id", ""),
        "assigned_by_name": user.get("name", ""),
    }
    store["shifts"].append(shift)
    store["transactions"].append(transaction("Assign Shift", user, {"shift_id": shift["id"], "staff_id": staff_id}))
    save_staff_store(store)
    return shift


def remove_shift(shift_id: str, user: dict[str, str]) -> None:
    """Remove a shift as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can remove shifts.")
    store = load_staff_store()
    if not any(shift.get("id") == shift_id for shift in store["shifts"]):
        raise ValueError("Shift not found.")
    store["shifts"] = [shift for shift in store["shifts"] if shift.get("id") != shift_id]
    store["transactions"].append(transaction("Remove Shift", user, {"shift_id": shift_id}))
    save_staff_store(store)


def add_department(name: str, user: dict[str, str]) -> None:
    """Add a department as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can manage departments.")
    store = load_staff_store()
    department = name.strip()
    if department and department not in store["departments"]:
        store["departments"].append(department)
        store["transactions"].append(transaction("Add Department", user, {"department": department}))
        save_staff_store(store)


def remove_department(name: str, user: dict[str, str]) -> None:
    """Remove a department as admin if it is unused."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can manage departments.")
    store = load_staff_store()
    if any(staff.get("department") == name for staff in store["staff"]):
        raise ValueError("Cannot remove a department assigned to staff.")
    store["departments"] = [department for department in store["departments"] if department != name]
    store["transactions"].append(transaction("Remove Department", user, {"department": name}))
    save_staff_store(store)


def get_staff_statistics() -> dict[str, object]:
    """Return staffing statistics."""
    store = load_staff_store()
    staff = store["staff"]
    shifts = store["shifts"]
    active_staff = [item for item in staff if item.get("status") == "Active"]
    today = date.today().isoformat()
    todays_shifts = [shift for shift in shifts if shift.get("shift_date") == today]
    return {
        "total_staff": len(staff),
        "active_staff": len(active_staff),
        "assigned_shifts": len(shifts),
        "todays_shifts": len(todays_shifts),
        "by_type": dict(Counter(str(item.get("staff_type", "Unknown")) for item in staff)),
        "by_department": dict(Counter(str(item.get("department", "Unknown")) for item in active_staff)),
        "shift_distribution": dict(Counter(str(item.get("shift_type", "Unknown")) for item in shifts)),
    }


def visible_shifts(user: dict[str, str]) -> list[dict[str, object]]:
    """Return shifts visible to a role."""
    store = load_staff_store()
    if user.get("role") == "admin":
        return store["shifts"]
    if user.get("role") == "doctor":
        linked_staff = [
            staff
            for staff in store["staff"]
            if staff.get("linked_user_id") == user.get("id") or staff.get("full_name") == user.get("name")
        ]
        staff_ids = {staff.get("id") for staff in linked_staff}
        own = [shift for shift in store["shifts"] if shift.get("staff_id") in staff_ids]
        if own:
            return own
        return store["shifts"]
    return []


def predict_staff_requirements() -> dict[str, object]:
    """Predict staff requirements from appointments, beds, and resource utilization."""
    appointments = load_json("appointments.json", default=[])
    pending_or_approved = [
        item for item in appointments if item.get("status") in {"Pending", "Approved"} and item.get("appointment_date")
    ]
    today = date.today().isoformat()
    todays_appointments = len([item for item in pending_or_approved if item.get("appointment_date") == today])
    bed_stats = get_bed_statistics()
    resources = resource_metrics()

    occupied_beds = int(bed_stats.get("occupied_beds", 0) or 0)
    icu_occupancy = float(bed_stats.get("icu_occupancy", 0) or 0)
    emergency_occupancy = float(bed_stats.get("emergency_occupancy", 0) or 0)
    resource_utilization = float(resources.get("utilization_percent", 0) or 0)

    suggested_doctors = max(1, round((todays_appointments / 8) + (occupied_beds / 20) + (icu_occupancy / 100)))
    suggested_nurses = max(2, round((occupied_beds / 5) + (icu_occupancy / 25) + (emergency_occupancy / 30)))
    suggested_technicians = max(1, round((resource_utilization / 30) + (todays_appointments / 15)))
    suggested_support = max(1, round((occupied_beds / 12) + (resource_utilization / 40)))

    alerts = []
    if todays_appointments >= 20 or emergency_occupancy >= 80:
        alerts.append("Peak Hour Alert: High outpatient or emergency load expected today.")
    current = get_staff_statistics()["by_type"]
    suggestions = {
        "Doctors": suggested_doctors,
        "Nurses": suggested_nurses,
        "Technicians": suggested_technicians,
        "Support Staff": suggested_support,
    }
    for staff_type, required in suggestions.items():
        available = int(current.get(staff_type, 0) or 0)
        if available < required:
            alerts.append(f"Staffing Gap Alert: {staff_type} need {required}, available {available}.")

    forecast = []
    for offset in range(7):
        day = date.today() + timedelta(days=offset)
        day_key = day.isoformat()
        daily_appointments = len([item for item in pending_or_approved if item.get("appointment_date") == day_key])
        forecast.append(
            {
                "date": day_key,
                "suggested_staff_count": max(
                    4,
                    round(
                        (daily_appointments / 5)
                        + (occupied_beds / 8)
                        + (icu_occupancy / 30)
                        + (resource_utilization / 35)
                    ),
                ),
            }
        )

    return {
        "suggested_staff_count": suggestions,
        "peak_hour_alerts": alerts,
        "staffing_gap_alerts": [alert for alert in alerts if alert.startswith("Staffing Gap Alert")],
        "forecast": forecast,
        "signals": {
            "todays_appointments": todays_appointments,
            "occupied_beds": occupied_beds,
            "icu_occupancy": icu_occupancy,
            "emergency_occupancy": emergency_occupancy,
            "resource_utilization": resource_utilization,
        },
    }


def department_staffing_rows() -> list[dict[str, object]]:
    """Return department staffing rows."""
    store = load_staff_store()
    counter = defaultdict(lambda: Counter())
    for staff in store["staff"]:
        counter[str(staff.get("department", "Unknown"))][str(staff.get("staff_type", "Unknown"))] += 1
    rows = []
    for department, counts in counter.items():
        for staff_type, count in counts.items():
            rows.append({"Department": department, "Staff Type": staff_type, "Count": count})
    return rows
