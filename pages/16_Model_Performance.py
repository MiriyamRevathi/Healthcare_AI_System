"""Model performance and prediction analytics page."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import require_authenticated
from utils.prediction_engine import visible_prediction_history
from utils.ui import configure_page, render_sidebar_user


METRICS_PATH = Path(__file__).resolve().parent.parent / "models" / "model_metrics.json"
METRIC_LABELS = {
    "accuracy": "Accuracy",
    "precision": "Precision",
    "recall": "Recall",
    "f1_score": "F1 Score",
    "roc_auc": "ROC AUC",
}


def load_model_metrics() -> dict[str, dict[str, float]]:
    """Load trained model metrics."""
    if not METRICS_PATH.exists():
        return {}
    with METRICS_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def metric_rows(metrics: dict[str, dict[str, float]]) -> list[dict[str, object]]:
    """Convert nested metrics to chart-friendly rows."""
    rows = []
    for disease, disease_metrics in metrics.items():
        for metric_key, value in disease_metrics.items():
            rows.append(
                {
                    "Disease": disease.replace("_", " ").title(),
                    "Metric": METRIC_LABELS.get(metric_key, metric_key),
                    "Score": value,
                }
            )
    return rows


def render_prediction_analytics(user: dict[str, str]) -> None:
    """Render role-aware prediction analytics."""
    history = visible_prediction_history(user)
    st.subheader("Prediction Analytics")
    if not history:
        st.info("No disease prediction history is available yet.")
        return

    rows = []
    for item in history:
        for result in item.get("results", []):
            rows.append(
                {
                    "Patient": item.get("created_by_name"),
                    "Disease": result.get("predicted_disease"),
                    "Probability": result.get("probability_score"),
                    "Risk Level": result.get("risk_level"),
                }
            )
    frame = pd.DataFrame(rows)
    st.dataframe(frame, use_container_width=True, hide_index=True)
    st.plotly_chart(
        px.box(frame, x="Disease", y="Probability", color="Risk Level", title="Prediction Probability Spread"),
        use_container_width=True,
    )


def main() -> None:
    """Render model metrics and role-aware prediction analytics."""
    configure_page("Model Performance", allowed_roles={"doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    st.title("Model Performance")
    st.caption("Evaluate disease prediction models and review prediction analytics.")

    metrics = load_model_metrics()
    if not metrics:
        st.warning("No trained model metrics found. Run the training scripts in the models folder first.")
    else:
        rows = metric_rows(metrics)
        frame = pd.DataFrame(rows)
        st.subheader("Performance Metrics")
        st.dataframe(frame, use_container_width=True, hide_index=True)
        st.plotly_chart(
            px.bar(frame, x="Disease", y="Score", color="Metric", barmode="group", range_y=[0, 1], title="Model Metrics"),
            use_container_width=True,
        )

        for disease, disease_metrics in metrics.items():
            cols = st.columns(5)
            st.markdown(f"#### {disease.replace('_', ' ').title()}")
            for index, metric_key in enumerate(["accuracy", "precision", "recall", "f1_score", "roc_auc"]):
                cols[index].metric(METRIC_LABELS[metric_key], disease_metrics.get(metric_key, 0))

    if user.get("role") in {"doctor", "admin", "patient"}:
        render_prediction_analytics(user)


main()
