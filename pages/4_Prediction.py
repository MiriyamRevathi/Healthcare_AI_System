"""Prediction workflow placeholder page."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import streamlit as st

from models.prediction_model import HealthcarePredictionModel
from utils.auth import require_any_role
from utils.storage import load_json, save_json
from utils.ui import configure_page, render_sidebar_user


def main() -> None:
    configure_page("Healthcare Prediction", allowed_roles={"patient", "doctor"})
    user = require_any_role({"patient", "doctor"})
    render_sidebar_user(user)

    st.title("Healthcare Prediction")
    st.caption("Starter prediction workflow ready for model integration.")

    with st.form("prediction_form"):
        age = st.number_input("Age", min_value=0, max_value=125, value=40)
        systolic_bp = st.number_input("Systolic blood pressure", min_value=40, max_value=260, value=120)
        glucose = st.number_input("Glucose level", min_value=30, max_value=500, value=100)
        submitted = st.form_submit_button("Generate preliminary risk")

    if submitted:
        result = HealthcarePredictionModel().predict(age=age, systolic_bp=systolic_bp, glucose=glucose)
        prediction = {
            "id": str(uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user["id"],
            "risk_score": result.risk_score,
            "inputs": {
                "age": age,
                "systolic_bp": systolic_bp,
                "glucose": glucose,
            },
            "model_version": result.model_version,
        }
        records = load_json("predictions.json", default=[])
        records.append(prediction)
        save_json("predictions.json", records)
        st.success(f"Preliminary risk score: {result.risk_score}")


main()
