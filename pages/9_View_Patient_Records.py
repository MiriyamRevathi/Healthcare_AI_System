"""Read and search patient records."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.auth import require_authenticated
from utils.patient_records import BLOOD_GROUPS, GENDERS, delete_patient_record, filter_patients, visible_patients
from utils.ui import configure_page, metric_cards, page_header, render_sidebar_user


def main() -> None:
    """Render searchable patient records with role-aware visibility."""
    configure_page("View Patient Records", allowed_roles={"doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    page_header(
        "Patient Records",
        "Search, filter, inspect, export, add, edit, and remove patient records based on clinical access.",
        "Patient Management",
    )

    records = visible_patients(user)
    metric_cards(
        [
            ("Visible Records", len(records), "Accessible to your role"),
            ("With Allergies", len([record for record in records if record.get("allergies")]), "Clinical flags"),
            ("With Reports", len([record for record in records if record.get("reports")]), "Uploaded files"),
            ("Conditions Logged", len([record for record in records if record.get("medical_conditions")]), "EHR signal"),
        ],
        columns=4,
    )

    action_cols = st.columns(3)
    with action_cols[0]:
        st.page_link("pages/8_Add_Patient_Record.py", label="Add patient record")
    with action_cols[1]:
        st.page_link("pages/10_Edit_Patient_Records.py", label="Edit patient records")
    with action_cols[2]:
        st.page_link("pages/18_Treatment_Recommendations.py", label="Open treatment plans")

    search_col, gender_col, blood_col = st.columns([2, 1, 1])
    search = search_col.text_input("Search patient", placeholder="Name, condition, or blood group")
    gender = gender_col.selectbox("Gender", ["All", *GENDERS])
    blood_group = blood_col.selectbox("Blood Group", ["All", *BLOOD_GROUPS])
    filtered = filter_patients(records, search=search, gender=gender, blood_group=blood_group)

    if not filtered:
        st.info("No patient records available.")
        return

    table_rows = [
        {
            "Patient ID": record.get("id"),
            "Full Name": record.get("full_name"),
            "Age": record.get("age"),
            "Gender": record.get("gender"),
            "Blood Group": record.get("blood_group"),
            "Emergency Contact": record.get("emergency_contact"),
        }
        for record in filtered
    ]
    table_frame = pd.DataFrame(table_rows)
    st.dataframe(table_frame, use_container_width=True, hide_index=True)
    st.download_button(
        "Export filtered patient records",
        data=table_frame.to_csv(index=False),
        file_name="patient_records.csv",
        mime="text/csv",
        use_container_width=True,
    )

    patient_options = {f"{record.get('full_name')} - {record.get('id')}": record for record in filtered}
    selected_label = st.selectbox("Open patient record", list(patient_options))
    selected = patient_options[selected_label]

    st.subheader(selected.get("full_name", "Patient Record"))
    info_col, medical_col = st.columns(2)
    with info_col:
        st.markdown("#### Patient Information")
        st.write(f"Age: {selected.get('age')}")
        st.write(f"Gender: {selected.get('gender')}")
        st.write(f"Height: {selected.get('height_cm')} cm")
        st.write(f"Weight: {selected.get('weight_kg')} kg")
        st.write(f"Blood Group: {selected.get('blood_group')}")
        st.write(f"Allergies: {selected.get('allergies') or 'None recorded'}")
        st.write(f"Insurance Details: {selected.get('insurance_details') or 'None recorded'}")
        st.write(f"Emergency Contact: {selected.get('emergency_contact') or 'None recorded'}")

    with medical_col:
        st.markdown("#### Medical Information")
        st.write(f"Medical Conditions: {selected.get('medical_conditions') or 'None recorded'}")
        st.write(f"Family History: {selected.get('family_history') or 'None recorded'}")
        st.write(f"Previous Treatments: {selected.get('previous_treatments') or 'None recorded'}")
        st.write(f"Current Medications: {selected.get('current_medications') or 'None recorded'}")
        st.write(f"Notes: {selected.get('notes') or 'None recorded'}")
        st.write(f"Doctor Notes: {selected.get('doctor_notes') or 'None recorded'}")
        st.write(f"Treatment Recommendations: {selected.get('treatment_recommendations') or 'None recorded'}")

    reports = selected.get("reports", [])
    st.markdown("#### Uploaded Reports")
    if reports:
        for report in reports:
            st.write(f"{report.get('report_type')}: {report.get('original_filename')} ({report.get('path')})")
    else:
        st.info("No reports uploaded for this patient.")

    if user.get("role") == "admin":
        st.divider()
        confirm = st.checkbox("I understand this will permanently delete the selected patient record.")
        if st.button("Delete patient record", type="secondary", disabled=not confirm):
            delete_patient_record(str(selected["id"]), user)
            st.success("Patient record deleted.")
            st.rerun()


main()
