"""Reports workspace page."""

from __future__ import annotations

import streamlit as st

from utils.auth import require_any_role
from utils.storage import load_json
from utils.ui import configure_page, render_sidebar_user


def main() -> None:
    configure_page("Reports", allowed_roles={"doctor", "admin"})
    user = require_any_role({"admin", "doctor"})
    render_sidebar_user(user)

    st.title("Reports")
    st.caption("JSON-backed reporting starter view.")

    st.metric("Patients", len(load_json("patients.json", default=[])))
    st.metric("Predictions", len(load_json("predictions.json", default=[])))

    resources = load_json("resources.json", default={})
    st.subheader("Current Resources")
    st.json(resources)


main()
