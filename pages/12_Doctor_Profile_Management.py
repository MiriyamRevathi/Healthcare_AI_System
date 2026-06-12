"""Doctor profile and availability management."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.appointments import (
    DEFAULT_TIME_SLOTS,
    WEEK_DAYS,
    get_doctor_by_user,
    load_doctors,
    update_doctor_profile,
    upsert_doctor_profile,
)
from utils.auth import require_authenticated
from utils.ui import configure_page, render_sidebar_user


def main() -> None:
    """Render doctor profile view/edit and admin doctor directory."""
    configure_page("Doctor Profile Management", allowed_roles={"doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    st.title("Doctor Profile Management")
    st.caption("Manage doctor identity, specialization, and appointment availability.")

    if user.get("role") == "patient":
        st.subheader("Available Doctors")
        doctors = load_doctors()
        if not doctors:
            st.info("No doctor profiles are available yet.")
            return
        rows = [
            {
                "Doctor ID": doctor.get("doctor_id"),
                "Full Name": doctor.get("full_name"),
                "Specialization": doctor.get("specialization"),
                "Department": doctor.get("department"),
                "Available Days": ", ".join(doctor.get("available_days", [])),
            }
            for doctor in doctors
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        return

    if user.get("role") == "admin":
        st.subheader("All Doctor Profiles")
        doctors = load_doctors()
        if doctors:
            st.dataframe(pd.DataFrame(doctors), use_container_width=True, hide_index=True)
        else:
            st.info("No doctor profiles have been created.")

        if doctors:
            st.subheader("Admin Profile Editor")
            options = {f"{doctor.get('full_name')} - {doctor.get('doctor_id')}": doctor for doctor in doctors}
            selected = options[st.selectbox("Select doctor profile", list(options))]

            with st.form("admin_doctor_profile_form"):
                full_name = st.text_input("Full Name", value=str(selected.get("full_name") or ""))
                specialization = st.text_input("Specialization", value=str(selected.get("specialization") or ""))
                department = st.text_input("Department", value=str(selected.get("department") or ""))
                qualification = st.text_input("Qualification", value=str(selected.get("qualification") or ""))
                experience_years = st.number_input(
                    "Experience",
                    min_value=0,
                    max_value=70,
                    value=int(selected.get("experience_years") or 0),
                )
                available_days = st.multiselect(
                    "Available Days",
                    WEEK_DAYS,
                    default=[day for day in selected.get("available_days", []) if day in WEEK_DAYS],
                )
                available_time_slots = st.multiselect(
                    "Available Time Slots",
                    DEFAULT_TIME_SLOTS,
                    default=[slot for slot in selected.get("available_time_slots", []) if slot in DEFAULT_TIME_SLOTS],
                )
                submitted = st.form_submit_button("Save selected doctor profile", type="primary")

            if submitted:
                update_doctor_profile(
                    str(selected["id"]),
                    {
                        "full_name": full_name.strip(),
                        "specialization": specialization.strip(),
                        "department": department.strip(),
                        "qualification": qualification.strip(),
                        "experience_years": experience_years,
                        "available_days": available_days,
                        "available_time_slots": available_time_slots,
                    },
                    user,
                )
                st.success("Doctor profile updated.")
                st.rerun()
        return

    profile = get_doctor_by_user(user["id"]) or {}
    st.subheader("View Profile")
    if profile:
        st.json(profile)
    else:
        st.info("Create your doctor profile to begin receiving appointments.")

    st.subheader("Edit Profile and Availability")
    with st.form("doctor_profile_form"):
        full_name = st.text_input("Full Name", value=str(profile.get("full_name") or user.get("name", "")))
        specialization = st.text_input("Specialization", value=str(profile.get("specialization") or ""))
        department = st.text_input("Department", value=str(profile.get("department") or ""))
        qualification = st.text_input("Qualification", value=str(profile.get("qualification") or ""))
        experience_years = st.number_input(
            "Experience",
            min_value=0,
            max_value=70,
            value=int(profile.get("experience_years") or 0),
        )
        available_days = st.multiselect(
            "Available Days",
            WEEK_DAYS,
            default=[day for day in profile.get("available_days", []) if day in WEEK_DAYS],
        )
        available_time_slots = st.multiselect(
            "Available Time Slots",
            DEFAULT_TIME_SLOTS,
            default=[slot for slot in profile.get("available_time_slots", []) if slot in DEFAULT_TIME_SLOTS],
        )
        submitted = st.form_submit_button("Save doctor profile", type="primary")

    if submitted:
        upsert_doctor_profile(
            user,
            {
                "full_name": full_name.strip(),
                "specialization": specialization.strip(),
                "department": department.strip(),
                "qualification": qualification.strip(),
                "experience_years": experience_years,
                "available_days": available_days,
                "available_time_slots": available_time_slots,
            },
        )
        st.success("Doctor profile and availability saved.")
        st.rerun()


main()
