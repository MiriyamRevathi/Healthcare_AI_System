"""Downloadable CSV and PDF report generation."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pandas as pd

from utils.analytics_engine import (
    aggregate_bed_metrics,
    aggregate_patient_metrics,
    aggregate_prediction_metrics,
    aggregate_resource_metrics,
    aggregate_staff_metrics,
)
from utils.constants import REPORTS_DIR


GENERATED_DIR = REPORTS_DIR / "generated"
REPORT_TYPES = [
    "Disease Statistics Report",
    "Patient Recovery Report",
    "Resource Utilization Report",
    "Bed Occupancy Report",
    "Staff Performance Report",
    "Appointment Analytics Report",
    "OCR Medical Report Summary",
    "Prediction Analytics Report",
]
ADMIN_REPORTS = REPORT_TYPES
DOCTOR_REPORTS = [
    "Disease Statistics Report",
    "Patient Recovery Report",
    "Appointment Analytics Report",
    "OCR Medical Report Summary",
    "Prediction Analytics Report",
]
PATIENT_REPORTS = [
    "Personal Health Report",
    "Prediction History",
    "Appointment History",
]


def available_reports_for_role(role: str) -> list[str]:
    """Return report choices for a role."""
    if role == "admin":
        return ADMIN_REPORTS
    if role == "doctor":
        return DOCTOR_REPORTS
    if role == "patient":
        return PATIENT_REPORTS
    return []


def report_filename(report_type: str, extension: str) -> Path:
    """Return an output path for a generated report."""
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    slug = report_type.lower().replace(" ", "_").replace("/", "_")
    return GENERATED_DIR / f"{slug}_{uuid4().hex[:8]}.{extension}"


def frame_from_rows(rows: list[dict[str, object]]) -> pd.DataFrame:
    """Return a dataframe with at least one display row."""
    return pd.DataFrame(rows) if rows else pd.DataFrame([{"Message": "No data available"}])


def disease_statistics(user: dict[str, str]) -> pd.DataFrame:
    """Build disease statistics report data."""
    prediction = aggregate_prediction_metrics(user)
    rows = [{"Disease": key, "Count": value} for key, value in prediction["disease_distribution"].items()]
    return frame_from_rows(rows)


def patient_recovery(user: dict[str, str]) -> pd.DataFrame:
    """Build patient recovery report data."""
    return frame_from_rows(aggregate_prediction_metrics(user)["recovery_trends"])


def resource_utilization(user: dict[str, str]) -> pd.DataFrame:
    """Build resource utilization report data."""
    resource = aggregate_resource_metrics(user)
    rows = []
    for item in resource["resources"]:
        total = int(item.get("total", 0) or 0)
        allocated = int(item.get("allocated", 0) or 0)
        rows.append(
            {
                "Resource": item.get("name"),
                "Total": total,
                "Allocated": allocated,
                "Available": max(0, total - allocated),
                "Utilization %": round((allocated / total) * 100, 2) if total else 0,
            }
        )
    return frame_from_rows(rows)


def bed_occupancy(user: dict[str, str]) -> pd.DataFrame:
    """Build bed occupancy report data."""
    return frame_from_rows(aggregate_bed_metrics(user)["beds"])


def staff_performance(user: dict[str, str]) -> pd.DataFrame:
    """Build staff performance report data."""
    return frame_from_rows(aggregate_staff_metrics(user)["shifts"])


def appointment_analytics(user: dict[str, str]) -> pd.DataFrame:
    """Build appointment analytics report data."""
    return frame_from_rows(aggregate_patient_metrics(user)["appointments"])


def ocr_summary(user: dict[str, str]) -> pd.DataFrame:
    """Build OCR report summary data."""
    reports = aggregate_prediction_metrics(user)["reports"]
    rows = [
        {
            "Patient": item.get("uploaded_by_name"),
            "Report Type": item.get("report_type"),
            "Overall Status": item.get("analysis", {}).get("overall_status"),
            "Risk Alerts": ", ".join(item.get("analysis", {}).get("risk_alerts", [])),
            "Created At": item.get("created_at"),
        }
        for item in reports
    ]
    return frame_from_rows(rows)


def prediction_analytics(user: dict[str, str]) -> pd.DataFrame:
    """Build prediction analytics report data."""
    predictions = aggregate_prediction_metrics(user)["predictions"]
    rows = []
    for prediction in predictions:
        for result in prediction.get("results", []):
            rows.append(
                {
                    "Patient": prediction.get("created_by_name"),
                    "Disease": result.get("predicted_disease"),
                    "Probability": result.get("probability_score"),
                    "Risk Level": result.get("risk_level"),
                    "Created At": prediction.get("created_at"),
                }
            )
    return frame_from_rows(rows)


def personal_health(user: dict[str, str]) -> pd.DataFrame:
    """Build personal patient health report data."""
    return frame_from_rows(aggregate_patient_metrics(user)["patients"])


def report_dataframe(report_type: str, user: dict[str, str]) -> pd.DataFrame:
    """Return the dataframe for a selected report type."""
    builders = {
        "Disease Statistics Report": disease_statistics,
        "Patient Recovery Report": patient_recovery,
        "Resource Utilization Report": resource_utilization,
        "Bed Occupancy Report": bed_occupancy,
        "Staff Performance Report": staff_performance,
        "Appointment Analytics Report": appointment_analytics,
        "OCR Medical Report Summary": ocr_summary,
        "Prediction Analytics Report": prediction_analytics,
        "Personal Health Report": personal_health,
        "Prediction History": prediction_analytics,
        "Appointment History": appointment_analytics,
    }
    return builders[report_type](user)


def summary_statistics(report_type: str, user: dict[str, str]) -> list[dict[str, object]]:
    """Return KPI summary rows for PDF reports."""
    patient = aggregate_patient_metrics(user)
    prediction = aggregate_prediction_metrics(user)
    resource = aggregate_resource_metrics(user)
    bed = aggregate_bed_metrics(user)
    staff = aggregate_staff_metrics(user)
    return [
        {"KPI": "Report Type", "Value": report_type},
        {"KPI": "Generated At", "Value": datetime.now(timezone.utc).isoformat()},
        {"KPI": "Generated For", "Value": f"{user.get('name')} ({user.get('role')})"},
        {"KPI": "Patients", "Value": patient["total_patients"]},
        {"KPI": "Appointments", "Value": patient["total_appointments"]},
        {"KPI": "Disease Predictions", "Value": prediction["total_predictions"]},
        {"KPI": "Outcome Predictions", "Value": prediction["total_outcomes"]},
        {"KPI": "Resource Utilization %", "Value": resource["metrics"].get("utilization_percent", 0)},
        {"KPI": "Bed Occupancy %", "Value": bed["statistics"].get("occupancy_percent", 0)},
        {"KPI": "Active Staff", "Value": staff["statistics"].get("active_staff", 0)},
    ]


def generate_csv_report(report_type: str, user: dict[str, str]) -> tuple[Path, bytes]:
    """Generate and persist a CSV report."""
    frame = report_dataframe(report_type, user)
    data = frame.to_csv(index=False).encode("utf-8")
    path = report_filename(report_type, "csv")
    path.write_bytes(data)
    return path, data


def dataframe_table_data(frame: pd.DataFrame, max_rows: int = 25) -> list[list[str]]:
    """Convert a dataframe to ReportLab table data."""
    display = frame.head(max_rows).fillna("")
    return [list(display.columns)] + display.astype(str).values.tolist()


def generate_pdf_report(report_type: str, user: dict[str, str]) -> tuple[Path, bytes]:
    """Generate and persist a PDF report with KPIs and tables."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    frame = report_dataframe(report_type, user)
    summary_frame = pd.DataFrame(summary_statistics(report_type, user))
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=landscape(A4), rightMargin=24, leftMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("AI Healthcare System", styles["Title"]),
        Paragraph(report_type, styles["Heading2"]),
        Paragraph("Hospital Information: Intelligent Healthcare Prediction and Resource Management System", styles["Normal"]),
        Spacer(1, 0.2 * inch),
        Paragraph("Summary Statistics", styles["Heading3"]),
    ]

    for table_frame in [summary_frame, frame]:
        table = Table(dataframe_table_data(table_frame), repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 0.2 * inch))
        if table_frame is summary_frame:
            story.append(Paragraph("Report Data", styles["Heading3"]))

    story.append(Paragraph("Charts: Interactive Plotly charts are available in the Streamlit reporting page.", styles["Italic"]))
    document.build(story)
    data = buffer.getvalue()
    path = report_filename(report_type, "pdf")
    path.write_bytes(data)
    return path, data
