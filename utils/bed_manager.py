"""Hospital bed management helpers backed by beds.json."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from utils.storage import load_json, save_json


BED_TYPES = ["General Beds", "ICU Beds", "Emergency Beds", "Isolation Beds"]
BED_STATUSES = ["Available", "Occupied", "Maintenance"]
REQUEST_STATUSES = ["Pending", "Approved", "Rejected", "Allocated"]


def utc_now() -> str:
    """Return an ISO UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def default_store() -> dict[str, list[dict[str, object]]]:
    """Return the default bed store shape."""
    return {"beds": [], "requests": [], "transactions": []}


def load_bed_store() -> dict[str, list[dict[str, object]]]:
    """Load and normalize bed data."""
    raw = load_json("beds.json", default=default_store())
    if not isinstance(raw, dict):
        return default_store()
    return {
        "beds": list(raw.get("beds", [])),
        "requests": list(raw.get("requests", [])),
        "transactions": list(raw.get("transactions", [])),
    }


def save_bed_store(store: dict[str, list[dict[str, object]]]) -> None:
    """Persist bed data."""
    save_json("beds.json", store)


def transaction(action: str, bed_id: str, user: dict[str, str], details: dict[str, object] | None = None) -> dict[str, object]:
    """Create a bed transaction event."""
    return {
        "id": str(uuid4()),
        "action": action,
        "bed_id": bed_id,
        "created_at": utc_now(),
        "created_by": user.get("id", ""),
        "created_by_name": user.get("name", ""),
        "created_by_role": user.get("role", ""),
        "details": details or {},
    }


def add_bed(
    bed_number: str,
    bed_type: str,
    ward: str,
    floor: str,
    user: dict[str, str],
) -> dict[str, object]:
    """Add a bed as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can add beds.")
    store = load_bed_store()
    if any(bed.get("bed_number") == bed_number.strip() for bed in store["beds"]):
        raise ValueError("A bed with this number already exists.")
    bed = {
        "id": str(uuid4()),
        "bed_number": bed_number.strip(),
        "bed_type": bed_type,
        "ward": ward.strip(),
        "floor": floor.strip(),
        "status": "Available",
        "assigned_patient_id": "",
        "assigned_patient_name": "",
        "assigned_by": "",
        "assigned_at": "",
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }
    store["beds"].append(bed)
    store["transactions"].append(transaction("Add Bed", str(bed["id"]), user, {"bed_type": bed_type}))
    save_bed_store(store)
    return bed


def update_bed(
    bed_id: str,
    bed_number: str,
    bed_type: str,
    ward: str,
    floor: str,
    status: str,
    user: dict[str, str],
) -> dict[str, object]:
    """Update bed metadata as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can update beds.")
    store = load_bed_store()
    updated: dict[str, object] | None = None
    for bed in store["beds"]:
        if bed.get("id") != bed_id:
            continue
        if status == "Available" and bed.get("assigned_patient_id"):
            raise ValueError("Release the bed before setting it to Available.")
        bed.update(
            {
                "bed_number": bed_number.strip(),
                "bed_type": bed_type,
                "ward": ward.strip(),
                "floor": floor.strip(),
                "status": status,
                "updated_at": utc_now(),
            }
        )
        updated = bed
        break
    if updated is None:
        raise ValueError("Bed not found.")
    store["transactions"].append(transaction("Update Bed", bed_id, user, {"status": status}))
    save_bed_store(store)
    return updated


def delete_bed(bed_id: str, user: dict[str, str]) -> None:
    """Delete an unoccupied bed as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can delete beds.")
    store = load_bed_store()
    bed = next((item for item in store["beds"] if item.get("id") == bed_id), None)
    if bed is None:
        raise ValueError("Bed not found.")
    if bed.get("status") == "Occupied":
        raise ValueError("Occupied beds cannot be deleted.")
    store["beds"] = [item for item in store["beds"] if item.get("id") != bed_id]
    store["transactions"].append(transaction("Delete Bed", bed_id, user))
    save_bed_store(store)


def available_beds(bed_type: str | None = None) -> list[dict[str, object]]:
    """Return available beds, optionally filtered by type."""
    beds = [bed for bed in load_bed_store()["beds"] if bed.get("status") == "Available"]
    return [bed for bed in beds if bed.get("bed_type") == bed_type] if bed_type else beds


def allocate_bed(
    bed_id: str,
    patient_id: str,
    patient_name: str,
    user: dict[str, str],
    request_id: str = "",
) -> dict[str, object]:
    """Allocate an available bed as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can allocate beds.")
    store = load_bed_store()
    allocated: dict[str, object] | None = None
    for bed in store["beds"]:
        if bed.get("id") != bed_id:
            continue
        if bed.get("status") != "Available":
            raise ValueError("Selected bed is not available.")
        bed.update(
            {
                "status": "Occupied",
                "assigned_patient_id": patient_id.strip(),
                "assigned_patient_name": patient_name.strip() or "Patient",
                "assigned_by": user.get("id", ""),
                "assigned_at": utc_now(),
                "updated_at": utc_now(),
            }
        )
        allocated = bed
        break
    if allocated is None:
        raise ValueError("Bed not found.")
    for request in store["requests"]:
        if request.get("id") == request_id:
            request["status"] = "Allocated"
            request["updated_at"] = utc_now()
    store["transactions"].append(transaction("Allocate Bed", bed_id, user, {"patient_id": patient_id, "request_id": request_id}))
    save_bed_store(store)
    return allocated


def release_bed(bed_id: str, user: dict[str, str]) -> dict[str, object]:
    """Release an occupied bed as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can release beds.")
    store = load_bed_store()
    released: dict[str, object] | None = None
    for bed in store["beds"]:
        if bed.get("id") != bed_id:
            continue
        if bed.get("status") != "Occupied":
            raise ValueError("Only occupied beds can be released.")
        patient_id = bed.get("assigned_patient_id", "")
        bed.update(
            {
                "status": "Available",
                "assigned_patient_id": "",
                "assigned_patient_name": "",
                "assigned_by": "",
                "assigned_at": "",
                "updated_at": utc_now(),
            }
        )
        released = bed
        store["transactions"].append(transaction("Release Bed", bed_id, user, {"patient_id": patient_id}))
        break
    if released is None:
        raise ValueError("Bed not found.")
    save_bed_store(store)
    return released


def transfer_bed(current_bed_id: str, new_bed_id: str, user: dict[str, str]) -> dict[str, object]:
    """Transfer a patient from one occupied bed to another available bed."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can transfer beds.")
    store = load_bed_store()
    current = next((bed for bed in store["beds"] if bed.get("id") == current_bed_id), None)
    new = next((bed for bed in store["beds"] if bed.get("id") == new_bed_id), None)
    if current is None or new is None:
        raise ValueError("Selected bed not found.")
    if current.get("status") != "Occupied":
        raise ValueError("Current bed must be occupied.")
    if new.get("status") != "Available":
        raise ValueError("New bed must be available.")

    patient_id = str(current.get("assigned_patient_id", ""))
    patient_name = str(current.get("assigned_patient_name", ""))
    current.update(
        {
            "status": "Available",
            "assigned_patient_id": "",
            "assigned_patient_name": "",
            "assigned_by": "",
            "assigned_at": "",
            "updated_at": utc_now(),
        }
    )
    new.update(
        {
            "status": "Occupied",
            "assigned_patient_id": patient_id,
            "assigned_patient_name": patient_name,
            "assigned_by": user.get("id", ""),
            "assigned_at": utc_now(),
            "updated_at": utc_now(),
        }
    )
    store["transactions"].append(
        transaction("Transfer Bed", new_bed_id, user, {"from_bed_id": current_bed_id, "patient_id": patient_id})
    )
    save_bed_store(store)
    return new


def request_bed(bed_type: str, patient_id: str, patient_name: str, reason: str, user: dict[str, str]) -> dict[str, object]:
    """Create a doctor bed allocation request."""
    if user.get("role") != "doctor":
        raise PermissionError("Only doctors can request bed allocation.")
    store = load_bed_store()
    request = {
        "id": str(uuid4()),
        "bed_type": bed_type,
        "patient_id": patient_id.strip(),
        "patient_name": patient_name.strip() or "Patient",
        "reason": reason.strip(),
        "status": "Pending",
        "requested_by": user.get("id", ""),
        "requested_by_name": user.get("name", ""),
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }
    store["requests"].append(request)
    store["transactions"].append(transaction("Request Bed", "", user, {"bed_type": bed_type, "patient_id": patient_id}))
    save_bed_store(store)
    return request


def reject_request(request_id: str, user: dict[str, str]) -> dict[str, object]:
    """Reject a pending bed request as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can reject bed requests.")
    store = load_bed_store()
    updated: dict[str, object] | None = None
    for request in store["requests"]:
        if request.get("id") == request_id:
            request["status"] = "Rejected"
            request["updated_at"] = utc_now()
            updated = request
            break
    if updated is None:
        raise ValueError("Request not found.")
    store["transactions"].append(transaction("Reject Bed Request", "", user, {"request_id": request_id}))
    save_bed_store(store)
    return updated


def get_bed_statistics() -> dict[str, object]:
    """Return bed occupancy statistics."""
    beds = load_bed_store()["beds"]
    total = len(beds)
    occupied = len([bed for bed in beds if bed.get("status") == "Occupied"])
    available = len([bed for bed in beds if bed.get("status") == "Available"])
    by_type = Counter(str(bed.get("bed_type", "Unknown")) for bed in beds)
    occupied_by_type = Counter(str(bed.get("bed_type", "Unknown")) for bed in beds if bed.get("status") == "Occupied")

    def type_occupancy(bed_type: str) -> float:
        count = by_type.get(bed_type, 0)
        if count == 0:
            return 0.0
        return round((occupied_by_type.get(bed_type, 0) / count) * 100, 2)

    return {
        "total_beds": total,
        "available_beds": available,
        "occupied_beds": occupied,
        "occupancy_percent": round((occupied / total) * 100, 2) if total else 0,
        "icu_occupancy": type_occupancy("ICU Beds"),
        "emergency_occupancy": type_occupancy("Emergency Beds"),
        "by_type": dict(by_type),
        "occupied_by_type": dict(occupied_by_type),
    }


def visible_assignments(user: dict[str, str]) -> list[dict[str, object]]:
    """Return bed assignments visible to the current role."""
    occupied = [bed for bed in load_bed_store()["beds"] if bed.get("status") == "Occupied"]
    if user.get("role") == "patient":
        return [bed for bed in occupied if bed.get("assigned_patient_id") == user.get("id")]
    if user.get("role") in {"doctor", "admin"}:
        return occupied
    return []


def occupancy_trends(days: int = 14) -> list[dict[str, object]]:
    """Create historical occupancy trend rows from allocation/release transactions."""
    store = load_bed_store()
    today = date.today()
    rows = []
    transactions = store["transactions"]
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        day_key = day.isoformat()
        allocated = len(
            [
                item
                for item in transactions
                if item.get("action") in {"Allocate Bed", "Transfer Bed"}
                and str(item.get("created_at", "")).startswith(day_key)
            ]
        )
        released = len(
            [
                item
                for item in transactions
                if item.get("action") == "Release Bed" and str(item.get("created_at", "")).startswith(day_key)
            ]
        )
        rows.append({"date": day_key, "allocations": allocated, "releases": released, "net_demand": allocated - released})
    return rows


def predict_future_bed_demand(days: int = 7) -> list[dict[str, object]]:
    """Predict future bed demand using Prophet when available, otherwise moving average."""
    trends = occupancy_trends(30)
    try:
        from prophet import Prophet
        import pandas as pd

        frame = pd.DataFrame([{"ds": item["date"], "y": item["allocations"]} for item in trends])
        if frame["y"].sum() == 0:
            raise ValueError("No historical demand")
        model = Prophet(daily_seasonality=False, weekly_seasonality=True)
        model.fit(frame)
        future = model.make_future_dataframe(periods=days)
        forecast = model.predict(future).tail(days)
        return [
            {"date": row["ds"].date().isoformat(), "predicted_demand": max(0, round(float(row["yhat"]), 2)), "method": "Prophet"}
            for _, row in forecast.iterrows()
        ]
    except Exception:
        values = [int(item["allocations"]) for item in trends]
        recent = values[-7:] or [0]
        average = round(sum(recent) / len(recent), 2)
        start = date.today() + timedelta(days=1)
        return [
            {"date": (start + timedelta(days=offset)).isoformat(), "predicted_demand": average, "method": "Moving Average"}
            for offset in range(days)
        ]
