"""Patient appointment booking and rescheduling."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from utils.appointments import (
    available_slots,
    create_appointment,
    load_doctors,
    update_appointment,
    visible_appointments,
)
from utils.auth import require_authenticated
from utils.ui import configure_page, render_sidebar_user


def main() -> None:
    """Render patient appointment booking, cancellation, and rescheduling."""
    configure_page("Appointment Booking", allowed_roles={"patient"})
    user = require_authenticated()
    render_sidebar_user(user)

    st.title("Appointment Booking")
    st.caption("Select a doctor, view available slots, and manage your appointments.")

    if user.get("role") != "patient":
        st.info("Appointment booking is available for patient accounts. Use Appointment Management for staff workflows.")
        return

    doctors = load_doctors()
    if not doctors:
        st.info("No doctors are currently available for appointment booking.")
        return

    doctor_options = {
        f"{doctor.get('full_name')} - {doctor.get('specialization') or 'General'}": doctor for doctor in doctors
    }
    selected_label = st.selectbox("Select Doctor", list(doctor_options))
    selected_doctor = doctor_options[selected_label]
    selected_date = st.date_input("Appointment Date", min_value=date.today(), value=date.today() + timedelta(days=1))
    slots = available_slots(selected_doctor, selected_date)

    if slots:
        time_slot = st.selectbox("Available Slots", slots)
        reason = st.text_area("Reason for Visit")
        if st.button("Book Appointment", type="primary"):
            create_appointment(user, selected_doctor, selected_date, time_slot, reason)
            st.success("Appointment request submitted for approval.")
            st.rerun()
    else:
        st.warning("No available slots for this doctor on the selected date.")

    st.subheader("My Appointments")
    appointments = visible_appointments(user)
    if not appointments:
        st.info("You have not booked any appointments yet.")
        return

    st.dataframe(pd.DataFrame(appointments), use_container_width=True, hide_index=True)
    editable = [item for item in appointments if item.get("status") in {"Pending", "Approved"}]
    if not editable:
        return

    appointment_options = {f"{item.get('doctor_name')} - {item.get('appointment_date')} {item.get('time_slot')}": item for item in editable}
    selected_appointment = appointment_options[st.selectbox("Select appointment to manage", list(appointment_options))]

    action = st.radio("Action", ["Cancel Appointment", "Reschedule Appointment"], horizontal=True)
    if action == "Cancel Appointment":
        if st.button("Cancel Selected Appointment"):
            update_appointment(str(selected_appointment["id"]), {"status": "Cancelled"}, user)
            st.success("Appointment cancelled.")
            st.rerun()
    else:
        doctor = next((item for item in doctors if item.get("id") == selected_appointment.get("doctor_profile_id")), None)
        if not doctor:
            st.error("Doctor profile is no longer available.")
            return
        new_date = st.date_input("New Appointment Date", min_value=date.today(), value=date.today() + timedelta(days=1))
        new_slots = available_slots(doctor, new_date)
        if not new_slots:
            st.warning("No slots available for the new date.")
            return
        new_slot = st.selectbox("New Available Slot", new_slots)
        if st.button("Reschedule Selected Appointment"):
            update_appointment(
                str(selected_appointment["id"]),
                {"appointment_date": new_date.isoformat(), "time_slot": new_slot, "status": "Pending"},
                user,
            )
            st.success("Appointment rescheduled and sent for approval.")
            st.rerun()


main()
