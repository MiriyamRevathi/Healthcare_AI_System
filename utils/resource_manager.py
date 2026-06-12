"""Hospital resource management helpers backed by resources.json."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4

from utils.storage import load_json, save_json


RESOURCE_TYPES = [
    "General Beds",
    "ICU Beds",
    "Ventilators",
    "Oxygen Units",
    "Wheelchairs",
    "Medical Equipment",
]
REQUEST_STATUSES = ["Pending", "Approved", "Rejected", "Allocated", "Released"]


def utc_now() -> str:
    """Return an ISO-formatted UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def slugify(value: str) -> str:
    """Create a stable resource id from a name."""
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or f"resource_{uuid4().hex[:8]}"


def default_store() -> dict[str, list[dict[str, object]]]:
    """Return the default resources store shape."""
    return {"resources": [], "allocations": [], "requests": [], "transactions": []}


def normalize_store(raw: object) -> dict[str, list[dict[str, object]]]:
    """Normalize legacy or partial resource data."""
    store = default_store()
    if isinstance(raw, dict) and "resources" in raw:
        store["resources"] = list(raw.get("resources", []))
        store["allocations"] = list(raw.get("allocations", []))
        store["requests"] = list(raw.get("requests", []))
        store["transactions"] = list(raw.get("transactions", []))
        return store

    if isinstance(raw, dict):
        legacy_beds = int(raw.get("available_beds", 0) or 0)
        store["resources"] = [
            resource_record("General Beds", legacy_beds, "beds", 15, 5),
            resource_record("ICU Beds", 0, "beds", 8, 2),
            resource_record("Ventilators", 0, "units", 5, 2),
            resource_record("Oxygen Units", 0, "units", 25, 10),
            resource_record("Wheelchairs", 0, "chairs", 12, 5),
            resource_record("Medical Equipment", 0, "items", 10, 3),
        ]
    return store


def resource_record(
    name: str,
    total: int,
    unit: str,
    low_stock_threshold: int,
    critical_threshold: int,
    resource_id: str | None = None,
) -> dict[str, object]:
    """Create a resource record."""
    return {
        "id": resource_id or slugify(name),
        "name": name.strip(),
        "total": max(0, int(total)),
        "allocated": 0,
        "unit": unit.strip() or "units",
        "low_stock_threshold": max(0, int(low_stock_threshold)),
        "critical_threshold": max(0, int(critical_threshold)),
    }


def load_resource_store() -> dict[str, list[dict[str, object]]]:
    """Load resource data."""
    return normalize_store(load_json("resources.json", default=default_store()))


def save_resource_store(store: dict[str, list[dict[str, object]]]) -> None:
    """Persist resource data."""
    save_json("resources.json", store)


def available_quantity(resource: dict[str, object]) -> int:
    """Return available quantity for a resource."""
    return max(0, int(resource.get("total", 0) or 0) - int(resource.get("allocated", 0) or 0))


def utilization_percent(resource: dict[str, object]) -> float:
    """Return resource utilization percentage."""
    total = int(resource.get("total", 0) or 0)
    if total <= 0:
        return 0.0
    return round((int(resource.get("allocated", 0) or 0) / total) * 100, 2)


def alert_status(resource: dict[str, object]) -> str:
    """Return alert status for a resource."""
    available = available_quantity(resource)
    if available <= int(resource.get("critical_threshold", 0) or 0):
        return "Critical Resource Warning"
    if available <= int(resource.get("low_stock_threshold", 0) or 0):
        return "Low Stock Warning"
    return "Normal"


def resource_summary() -> list[dict[str, object]]:
    """Return resources with calculated fields."""
    rows = []
    for resource in load_resource_store()["resources"]:
        rows.append(
            {
                **resource,
                "available": available_quantity(resource),
                "utilization_percent": utilization_percent(resource),
                "alert": alert_status(resource),
            }
        )
    return rows


def get_resource(resource_id: str) -> dict[str, object] | None:
    """Return one resource by id."""
    return next((item for item in load_resource_store()["resources"] if item.get("id") == resource_id), None)


def add_resource(
    name: str,
    total: int,
    unit: str,
    low_stock_threshold: int,
    critical_threshold: int,
    user: dict[str, str],
) -> dict[str, object]:
    """Add a resource as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can add resources.")
    store = load_resource_store()
    resource = resource_record(name, total, unit, low_stock_threshold, critical_threshold)
    existing_ids = {item.get("id") for item in store["resources"]}
    if resource["id"] in existing_ids:
        resource["id"] = f"{resource['id']}_{uuid4().hex[:6]}"
    store["resources"].append(resource)
    store["transactions"].append(transaction("Add Resource", resource["id"], total, user))
    save_resource_store(store)
    return resource


def update_resource(
    resource_id: str,
    total: int,
    unit: str,
    low_stock_threshold: int,
    critical_threshold: int,
    user: dict[str, str],
) -> dict[str, object]:
    """Update a resource as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can update resources.")
    store = load_resource_store()
    updated: dict[str, object] | None = None
    for resource in store["resources"]:
        if resource.get("id") != resource_id:
            continue
        resource["total"] = max(int(resource.get("allocated", 0) or 0), int(total))
        resource["unit"] = unit.strip() or "units"
        resource["low_stock_threshold"] = max(0, int(low_stock_threshold))
        resource["critical_threshold"] = max(0, int(critical_threshold))
        updated = resource
        break
    if updated is None:
        raise ValueError("Resource not found.")
    store["transactions"].append(transaction("Update Resource", resource_id, int(total), user))
    save_resource_store(store)
    return updated


def delete_resource(resource_id: str, user: dict[str, str]) -> None:
    """Delete a resource as admin when nothing is allocated."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can delete resources.")
    store = load_resource_store()
    resource = next((item for item in store["resources"] if item.get("id") == resource_id), None)
    if resource is None:
        raise ValueError("Resource not found.")
    if int(resource.get("allocated", 0) or 0) > 0:
        raise ValueError("Release allocated units before deleting this resource.")
    store["resources"] = [item for item in store["resources"] if item.get("id") != resource_id]
    store["transactions"].append(transaction("Delete Resource", resource_id, 0, user))
    save_resource_store(store)


def transaction(action: str, resource_id: object, quantity: int, user: dict[str, str]) -> dict[str, object]:
    """Create a resource transaction record."""
    return {
        "id": str(uuid4()),
        "action": action,
        "resource_id": str(resource_id),
        "quantity": int(quantity),
        "created_at": utc_now(),
        "created_by": user.get("id", ""),
        "created_by_name": user.get("name", ""),
        "created_by_role": user.get("role", ""),
    }


def request_resource(resource_id: str, quantity: int, reason: str, user: dict[str, str]) -> dict[str, object]:
    """Create a resource request as a doctor."""
    if user.get("role") != "doctor":
        raise PermissionError("Only doctors can request resources.")
    if get_resource(resource_id) is None:
        raise ValueError("Resource not found.")
    request = {
        "id": str(uuid4()),
        "resource_id": resource_id,
        "quantity": max(1, int(quantity)),
        "reason": reason.strip(),
        "status": "Pending",
        "requested_by": user.get("id", ""),
        "requested_by_name": user.get("name", ""),
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }
    store = load_resource_store()
    store["requests"].append(request)
    store["transactions"].append(transaction("Request Resource", resource_id, int(quantity), user))
    save_resource_store(store)
    return request


def allocate_resource(
    resource_id: str,
    quantity: int,
    allocated_to_id: str,
    allocated_to_name: str,
    user: dict[str, str],
    request_id: str = "",
) -> dict[str, object]:
    """Allocate resource units as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can allocate resources.")
    store = load_resource_store()
    resource = next((item for item in store["resources"] if item.get("id") == resource_id), None)
    if resource is None:
        raise ValueError("Resource not found.")

    requested_quantity = max(1, int(quantity))
    if available_quantity(resource) < requested_quantity:
        raise ValueError("Not enough resource quantity available.")

    resource["allocated"] = int(resource.get("allocated", 0) or 0) + requested_quantity
    allocation = {
        "id": str(uuid4()),
        "resource_id": resource_id,
        "quantity": requested_quantity,
        "allocated_to_id": allocated_to_id.strip(),
        "allocated_to_name": allocated_to_name.strip() or "Unassigned",
        "status": "Allocated",
        "request_id": request_id,
        "allocated_at": utc_now(),
        "allocated_by": user.get("id", ""),
        "allocated_by_name": user.get("name", ""),
    }
    store["allocations"].append(allocation)
    for request in store["requests"]:
        if request.get("id") == request_id:
            request["status"] = "Allocated"
            request["updated_at"] = utc_now()
    store["transactions"].append(transaction("Allocate Resource", resource_id, requested_quantity, user))
    save_resource_store(store)
    return allocation


def release_resource(allocation_id: str, user: dict[str, str]) -> dict[str, object]:
    """Release an allocated resource as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can release resources.")
    store = load_resource_store()
    allocation = next((item for item in store["allocations"] if item.get("id") == allocation_id), None)
    if allocation is None:
        raise ValueError("Allocation not found.")
    if allocation.get("status") == "Released":
        raise ValueError("Allocation has already been released.")

    resource = next((item for item in store["resources"] if item.get("id") == allocation.get("resource_id")), None)
    if resource is not None:
        resource["allocated"] = max(0, int(resource.get("allocated", 0) or 0) - int(allocation.get("quantity", 0) or 0))
    allocation["status"] = "Released"
    allocation["released_at"] = utc_now()
    allocation["released_by"] = user.get("id", "")
    allocation["released_by_name"] = user.get("name", "")
    store["transactions"].append(
        transaction("Release Resource", allocation.get("resource_id", ""), int(allocation.get("quantity", 0) or 0), user)
    )
    save_resource_store(store)
    return allocation


def reject_request(request_id: str, user: dict[str, str]) -> dict[str, object]:
    """Reject a resource request as admin."""
    if user.get("role") != "admin":
        raise PermissionError("Only admins can reject resource requests.")
    store = load_resource_store()
    updated: dict[str, object] | None = None
    for request in store["requests"]:
        if request.get("id") == request_id:
            request["status"] = "Rejected"
            request["updated_at"] = utc_now()
            updated = request
            break
    if updated is None:
        raise ValueError("Request not found.")
    store["transactions"].append(transaction("Reject Request", updated.get("resource_id", ""), int(updated.get("quantity", 0) or 0), user))
    save_resource_store(store)
    return updated


def visible_allocations(user: dict[str, str]) -> list[dict[str, object]]:
    """Return allocations visible to the current role."""
    allocations = load_resource_store()["allocations"]
    if user.get("role") == "patient":
        return [item for item in allocations if item.get("allocated_to_id") == user.get("id") and item.get("status") == "Allocated"]
    if user.get("role") in {"doctor", "admin"}:
        return allocations
    return []


def resource_metrics() -> dict[str, int | float]:
    """Return resource dashboard metrics."""
    resources = resource_summary()
    total = sum(int(item.get("total", 0) or 0) for item in resources)
    allocated = sum(int(item.get("allocated", 0) or 0) for item in resources)
    available = sum(int(item.get("available", 0) or 0) for item in resources)
    low_stock = len([item for item in resources if item.get("alert") != "Normal"])
    utilization = round((allocated / total) * 100, 2) if total else 0
    return {
        "utilization_percent": utilization,
        "available_resources": available,
        "allocated_resources": allocated,
        "low_stock_resources": low_stock,
    }


def demand_trends() -> list[dict[str, object]]:
    """Return demand counts by resource."""
    store = load_resource_store()
    counter = Counter(str(item.get("resource_id")) for item in store["requests"] + store["allocations"])
    names = {str(item.get("id")): str(item.get("name")) for item in store["resources"]}
    return [{"Resource": names.get(resource_id, resource_id), "Demand": count} for resource_id, count in counter.items()]
