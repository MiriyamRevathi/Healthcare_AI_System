"""OCR and medical report analysis helpers."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from utils.constants import REPORTS_DIR
from utils.storage import load_json, save_json


SUPPORTED_REPORT_TYPES = [
    "Blood Test Reports",
    "CBC Reports",
    "Glucose Reports",
    "Cholesterol Reports",
    "Kidney Function Reports",
]
SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
STATUS_NORMAL = "Normal"
STATUS_WARNING = "Warning"
STATUS_CRITICAL = "Critical"

REFERENCE_RANGES = {
    "glucose": {"label": "Glucose", "unit": "mg/dL", "normal_max": 140, "critical_min": 200},
    "cholesterol": {"label": "Cholesterol", "unit": "mg/dL", "normal_max": 200, "critical_min": 240},
    "hemoglobin": {"label": "Hemoglobin", "unit": "g/dL", "normal_min": 12, "normal_max": 17, "critical_min": 8},
    "creatinine": {"label": "Creatinine", "unit": "mg/dL", "normal_max": 1.3, "critical_min": 2.0},
    "blood_pressure": {"label": "Blood Pressure", "unit": "mmHg", "normal_max": 120, "critical_min": 180},
}


def utc_now() -> str:
    """Return an ISO UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def dependency_message(package: str) -> str:
    """Return a clear dependency installation message."""
    return f"{package} is required for OCR. Install project dependencies with: pip install -r requirements.txt"


def extract_text_from_image(image_path: str | Path) -> str:
    """Extract text from PNG/JPG/JPEG medical report images using EasyOCR."""
    try:
        import cv2
        import easyocr
        import numpy as np
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(dependency_message("EasyOCR, OpenCV, Pillow, and NumPy")) from exc

    image = Image.open(image_path).convert("RGB")
    image_array = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(image_array, cv2.COLOR_BGR2GRAY)
    processed = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]

    reader = easyocr.Reader(["en"], gpu=False)
    results = reader.readtext(processed, detail=0, paragraph=True)
    return "\n".join(str(item) for item in results).strip()


def extract_text_from_pdf(pdf_path: str | Path) -> str:
    """Extract text from PDF reports using PyMuPDF with OCR fallback for scanned pages."""
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError(dependency_message("PyMuPDF")) from exc

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    document = fitz.open(pdf_path)
    extracted_pages: list[str] = []
    temp_paths: list[Path] = []
    try:
        for page_index, page in enumerate(document):
            text = page.get_text("text").strip()
            if text:
                extracted_pages.append(text)
                continue

            pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            temp_path = REPORTS_DIR / f"ocr_page_{uuid4().hex}_{page_index}.png"
            pixmap.save(temp_path)
            temp_paths.append(temp_path)
            extracted_pages.append(extract_text_from_image(temp_path))
    finally:
        document.close()
        for temp_path in temp_paths:
            temp_path.unlink(missing_ok=True)

    return "\n\n".join(page for page in extracted_pages if page).strip()


def first_number(patterns: list[str], text: str) -> float | None:
    """Find the first numeric value matching any pattern."""
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return float(match.group(1))
    return None


def extract_medical_values(text: str) -> dict[str, float | None]:
    """Extract supported medical values from OCR text."""
    compact = text.replace("\n", " ")
    systolic = first_number(
        [
            r"blood\s*pressure\s*[:\-]?\s*(\d{2,3})\s*/\s*\d{2,3}",
            r"\bBP\s*[:\-]?\s*(\d{2,3})\s*/\s*\d{2,3}",
        ],
        compact,
    )
    return {
        "glucose": first_number([r"glucose\s*[:\-]?\s*(\d+(?:\.\d+)?)", r"blood\s*sugar\s*[:\-]?\s*(\d+(?:\.\d+)?)"], compact),
        "cholesterol": first_number([r"cholesterol\s*[:\-]?\s*(\d+(?:\.\d+)?)", r"total\s*cholesterol\s*[:\-]?\s*(\d+(?:\.\d+)?)"], compact),
        "hemoglobin": first_number([r"hemoglobin\s*[:\-]?\s*(\d+(?:\.\d+)?)", r"\bHb\s*[:\-]?\s*(\d+(?:\.\d+)?)"], compact),
        "creatinine": first_number([r"creatinine\s*[:\-]?\s*(\d+(?:\.\d+)?)", r"serum\s*creatinine\s*[:\-]?\s*(\d+(?:\.\d+)?)"], compact),
        "blood_pressure": systolic,
    }


def evaluate_value(metric: str, value: float | None) -> dict[str, object]:
    """Evaluate one extracted value against simple clinical thresholds."""
    reference = REFERENCE_RANGES[metric]
    if value is None:
        return {"metric": reference["label"], "value": None, "unit": reference["unit"], "status": "Not Found", "alert": ""}

    status = STATUS_NORMAL
    alert = ""
    if metric == "hemoglobin":
        if value < float(reference["critical_min"]):
            status = STATUS_CRITICAL
            alert = "Critical low hemoglobin alert"
        elif value < float(reference["normal_min"]) or value > float(reference["normal_max"]):
            status = STATUS_WARNING
            alert = "Hemoglobin outside reference range"
    else:
        if value >= float(reference["critical_min"]):
            status = STATUS_CRITICAL
        elif value > float(reference["normal_max"]):
            status = STATUS_WARNING

        if metric == "glucose" and value > 200:
            alert = "High Diabetes Risk"
        elif metric == "creatinine" and value >= float(reference["critical_min"]):
            alert = "Kidney Risk Alert"
        elif metric == "cholesterol" and value >= float(reference["critical_min"]):
            alert = "High Cardiovascular Risk"
        elif metric == "blood_pressure" and value >= float(reference["critical_min"]):
            alert = "Hypertensive Crisis Risk"

    return {
        "metric": reference["label"],
        "value": value,
        "unit": reference["unit"],
        "status": status,
        "alert": alert,
    }


def detect_abnormal_values(values: dict[str, float | None]) -> list[dict[str, object]]:
    """Classify extracted values as Normal, Warning, or Critical."""
    return [evaluate_value(metric, values.get(metric)) for metric in REFERENCE_RANGES]


def analyze_medical_report(text: str, report_type: str) -> dict[str, object]:
    """Analyze OCR text and return extracted values, statuses, and risk alerts."""
    values = extract_medical_values(text)
    findings = detect_abnormal_values(values)
    risk_alerts = [str(item["alert"]) for item in findings if item.get("alert")]
    status_priority = {STATUS_CRITICAL: 3, STATUS_WARNING: 2, STATUS_NORMAL: 1, "Not Found": 0}
    overall_status = max(findings, key=lambda item: status_priority.get(str(item["status"]), 0))["status"]
    return {
        "report_type": report_type,
        "extracted_values": values,
        "findings": findings,
        "risk_alerts": risk_alerts,
        "overall_status": overall_status,
    }


def safe_filename(filename: str) -> str:
    """Return a conservative filename for local report storage."""
    path = Path(filename)
    clean_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", path.stem).strip("_") or "medical_report"
    return f"{clean_stem}{path.suffix.lower()}"


def save_uploaded_report(uploaded_file: object) -> dict[str, str]:
    """Save an uploaded report file in the reports folder."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    original_name = safe_filename(getattr(uploaded_file, "name", "medical_report"))
    suffix = Path(original_name).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file type.")

    stored_name = f"analysis_{uuid4().hex}_{original_name}"
    destination = REPORTS_DIR / stored_name
    with destination.open("wb") as file:
        file.write(uploaded_file.getbuffer())
    return {"original_filename": original_name, "stored_filename": stored_name, "path": str(Path("reports") / stored_name)}


def extract_text(file_path: str | Path) -> str:
    """Extract report text based on file extension."""
    suffix = Path(file_path).suffix.lower()
    if suffix == ".pdf":
        return extract_text_from_pdf(file_path)
    if suffix in {".png", ".jpg", ".jpeg"}:
        return extract_text_from_image(file_path)
    raise ValueError("Unsupported file type.")


def save_analysis_record(
    user: dict[str, str],
    report_type: str,
    file_info: dict[str, str],
    extracted_text: str,
    analysis: dict[str, object],
) -> dict[str, object]:
    """Persist report analysis history."""
    record = {
        "id": str(uuid4()),
        "created_at": utc_now(),
        "uploaded_by": user.get("id", ""),
        "uploaded_by_name": user.get("name", ""),
        "uploaded_by_role": user.get("role", ""),
        "report_type": report_type,
        "file": file_info,
        "extracted_text": extracted_text,
        "analysis": analysis,
        "doctor_observations": "",
    }
    records = load_json("report_analysis.json", default=[])
    records.append(record)
    save_json("report_analysis.json", records)
    return record


def visible_report_analyses(user: dict[str, str]) -> list[dict[str, object]]:
    """Return report analyses visible to the current role."""
    records = load_json("report_analysis.json", default=[])
    if user.get("role") == "patient":
        return [record for record in records if record.get("uploaded_by") == user.get("id")]
    if user.get("role") in {"doctor", "admin"}:
        return records
    return []


def update_doctor_observations(record_id: str, observations: str, user: dict[str, str]) -> dict[str, object]:
    """Add doctor observations to a report analysis."""
    if user.get("role") not in {"doctor", "admin"}:
        raise PermissionError("Only doctors and admins can add observations.")

    records = load_json("report_analysis.json", default=[])
    updated: dict[str, object] | None = None
    for record in records:
        if record.get("id") != record_id:
            continue
        record["doctor_observations"] = observations.strip()
        record["reviewed_by"] = user.get("id", "")
        record["reviewed_by_name"] = user.get("name", "")
        record["reviewed_at"] = utc_now()
        updated = record
        break

    if updated is None:
        raise ValueError("Report analysis not found.")
    save_json("report_analysis.json", records)
    return updated


def risk_distribution(records: list[dict[str, object]]) -> list[dict[str, object]]:
    """Return overall status counts."""
    counter = Counter(str(record.get("analysis", {}).get("overall_status", "Unknown")) for record in records)
    return [{"Status": status, "Count": count} for status, count in counter.items()]


def abnormal_value_rows(records: list[dict[str, object]]) -> list[dict[str, object]]:
    """Return abnormal values across records for dashboard charts."""
    rows: list[dict[str, object]] = []
    for record in records:
        for finding in record.get("analysis", {}).get("findings", []):
            if finding.get("status") in {STATUS_WARNING, STATUS_CRITICAL}:
                rows.append(
                    {
                        "Patient": record.get("uploaded_by_name", "Unknown"),
                        "Report Type": record.get("report_type", "Unknown"),
                        "Metric": finding.get("metric"),
                        "Value": finding.get("value"),
                        "Status": finding.get("status"),
                    }
                )
    return rows
