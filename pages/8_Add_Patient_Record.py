"""Create patient records."""

from __future__ import annotations

from uuid import uuid4

import streamlit as st

from utils.auth import require_authenticated
from utils.patient_records import (
    BLOOD_GROUPS,
    GENDERS,
    REPORT_TYPES,
    can_create_patient,
    create_patient_record,
    get_patient_for_user,
    save_uploaded_report,
)
from utils.ui import configure_page, render_sidebar_user


def main() -> None:
    """Render the create patient record workflow."""
    configure_page("Add Patient Record", allowed_roles={"doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    if not can_create_patient(user):
        st.error("You do not have access to create patient records.")
        st.stop()

    st.title("Add Patient Record")
    st.caption("Create a complete JSON-backed patient profile with optional medical reports.")

    existing = get_patient_for_user(user["id"]) if user.get("role") == "patient" else None
    if existing:
        st.info("Your patient record already exists. Use Edit Patient Records to update allowed fields.")
        st.stop()

    record_id = str(uuid4())
    with st.form("add_patient_record_form", clear_on_submit=False):
        st.subheader("Patient Information")
        col1, col2, col3 = st.columns(3)
        full_name = col1.text_input("Full Name", value=user.get("name", "") if user.get("role") == "patient" else "")
        age = col2.number_input("Age", min_value=0, max_value=125, value=0)
        gender = col3.selectbox("Gender", GENDERS)

        col4, col5, col6 = st.columns(3)
        height_cm = col4.number_input("Height", min_value=0.0, max_value=260.0, value=0.0, step=0.5)
        weight_kg = col5.number_input("Weight", min_value=0.0, max_value=400.0, value=0.0, step=0.5)
        blood_group = col6.selectbox("Blood Group", BLOOD_GROUPS)

        allergies = st.text_area("Allergies")
        medical_conditions = st.text_area("Medical Conditions")
        family_history = st.text_area("Family History")
        insurance_details = st.text_area("Insurance Details")
        emergency_contact = st.text_input("Emergency Contact")

        st.subheader("Medical Information")
        previous_treatments = st.text_area("Previous Treatments")
        current_medications = st.text_area("Current Medications")
        notes = st.text_area("Notes")

        report_type = st.selectbox("Report category for uploads", REPORT_TYPES)
        uploaded_files = st.file_uploader(
            "Upload blood test, X-Ray, MRI, or PDF reports",
            type=["pdf", "png", "jpg", "jpeg"],
            accept_multiple_files=True,
        )
        submitted = st.form_submit_button("Create patient record", type="primary")

    if submitted:
        if not full_name.strip():
            st.error("Full Name is required.")
            return

        reports = [save_uploaded_report(file, record_id, report_type) for file in uploaded_files]
        payload = {
            "id": record_id,
            "user_id": user["id"] if user.get("role") == "patient" else "",
            "full_name": full_name.strip(),
            "age": age,
            "gender": gender,
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "blood_group": blood_group,
            "allergies": allergies.strip(),
            "medical_conditions": medical_conditions.strip(),
            "family_history": family_history.strip(),
            "insurance_details": insurance_details.strip(),
            "emergency_contact": emergency_contact.strip(),
            "previous_treatments": previous_treatments.strip(),
            "current_medications": current_medications.strip(),
            "notes": notes.strip(),
            "reports": reports,
        }
        create_patient_record(payload)
        st.success("Patient record created successfully.")


main()
