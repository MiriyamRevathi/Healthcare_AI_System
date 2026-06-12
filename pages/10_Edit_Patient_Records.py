"""Update patient records with role-aware permissions."""

from __future__ import annotations

import streamlit as st

from utils.auth import require_authenticated
from utils.patient_records import (
    BLOOD_GROUPS,
    GENDERS,
    REPORT_TYPES,
    save_uploaded_report,
    update_patient_record,
    visible_patients,
)
from utils.ui import configure_page, render_sidebar_user


def main() -> None:
    """Render edit workflows for patient, doctor, and admin roles."""
    configure_page("Edit Patient Records", allowed_roles={"doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    st.title("Edit Patient Records")
    st.caption("Patients can update limited profile fields, doctors can add clinical notes, and admins have full access.")

    records = visible_patients(user)
    if not records:
        st.info("No patient records are available to edit.")
        return

    patient_options = {f"{record.get('full_name')} - {record.get('id')}": record for record in records}
    selected_label = st.selectbox("Select patient record", list(patient_options))
    selected = patient_options[selected_label]
    role = user.get("role")

    if role == "doctor":
        with st.form("doctor_patient_edit_form"):
            doctor_notes = st.text_area("Doctor Notes", value=str(selected.get("doctor_notes") or ""))
            treatment_recommendations = st.text_area(
                "Treatment Recommendations",
                value=str(selected.get("treatment_recommendations") or ""),
            )
            submitted = st.form_submit_button("Save clinical updates", type="primary")

        if submitted:
            update_patient_record(
                str(selected["id"]),
                {
                    "doctor_notes": doctor_notes.strip(),
                    "treatment_recommendations": treatment_recommendations.strip(),
                },
                user,
            )
            st.success("Clinical updates saved.")
            st.rerun()
        return

    with st.form("patient_record_edit_form"):
        st.subheader("Patient Information")
        col1, col2, col3 = st.columns(3)
        full_name = col1.text_input("Full Name", value=str(selected.get("full_name") or ""))
        age = col2.number_input("Age", min_value=0, max_value=125, value=int(selected.get("age") or 0))
        gender = col3.selectbox("Gender", GENDERS, index=GENDERS.index(str(selected.get("gender") or "Prefer not to say")))

        col4, col5, col6 = st.columns(3)
        height_cm = col4.number_input("Height", min_value=0.0, max_value=260.0, value=float(selected.get("height_cm") or 0), step=0.5)
        weight_kg = col5.number_input("Weight", min_value=0.0, max_value=400.0, value=float(selected.get("weight_kg") or 0), step=0.5)
        blood_value = str(selected.get("blood_group") or "Unknown")
        blood_group = col6.selectbox("Blood Group", BLOOD_GROUPS, index=BLOOD_GROUPS.index(blood_value))

        allergies = st.text_area("Allergies", value=str(selected.get("allergies") or ""))
        insurance_details = st.text_area("Insurance Details", value=str(selected.get("insurance_details") or ""))
        emergency_contact = st.text_input("Emergency Contact", value=str(selected.get("emergency_contact") or ""))
        current_medications = st.text_area("Current Medications", value=str(selected.get("current_medications") or ""))

        admin_updates = {}
        if role == "admin":
            st.subheader("Admin Medical Fields")
            admin_updates = {
                "medical_conditions": st.text_area("Medical Conditions", value=str(selected.get("medical_conditions") or "")),
                "family_history": st.text_area("Family History", value=str(selected.get("family_history") or "")),
                "previous_treatments": st.text_area("Previous Treatments", value=str(selected.get("previous_treatments") or "")),
                "notes": st.text_area("Notes", value=str(selected.get("notes") or "")),
                "doctor_notes": st.text_area("Doctor Notes", value=str(selected.get("doctor_notes") or "")),
                "treatment_recommendations": st.text_area(
                    "Treatment Recommendations",
                    value=str(selected.get("treatment_recommendations") or ""),
                ),
            }
            report_type = st.selectbox("Report category for new uploads", REPORT_TYPES)
            uploaded_files = st.file_uploader(
                "Upload additional reports",
                type=["pdf", "png", "jpg", "jpeg"],
                accept_multiple_files=True,
            )
        else:
            report_type = ""
            uploaded_files = []

        submitted = st.form_submit_button("Save record updates", type="primary")

    if submitted:
        reports = list(selected.get("reports", []))
        if role == "admin" and uploaded_files:
            reports.extend(save_uploaded_report(file, str(selected["id"]), report_type) for file in uploaded_files)

        updates = {
            "full_name": full_name.strip(),
            "age": age,
            "gender": gender,
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "blood_group": blood_group,
            "allergies": allergies.strip(),
            "insurance_details": insurance_details.strip(),
            "emergency_contact": emergency_contact.strip(),
            "current_medications": current_medications.strip(),
            "reports": reports,
        }
        updates.update({key: value.strip() for key, value in admin_updates.items()})
        update_patient_record(str(selected["id"]), updates, user)
        st.success("Patient record updated.")
        st.rerun()


main()
