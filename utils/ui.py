"""Reusable Streamlit UI helpers."""

from __future__ import annotations

import time

import streamlit as st

from utils.auth import logout
from utils.chatbot_engine import (
    SUGGESTED_QUESTIONS,
    clear_chat_history,
    get_response,
    load_chat_history,
    save_chat,
)
from utils.storage import load_json


ROLE_NAV_ITEMS = {
    "patient": [
        ("Dashboard", "pages/7_Patient_Dashboard.py"),
        ("Profile", "pages/6_Profile.py"),
        ("Appointments", "pages/13_Appointment_Booking.py"),
        ("Disease Prediction", "pages/15_Disease_Prediction.py"),
        ("Outcome Prediction", "pages/17_Outcome_Prediction.py"),
        ("Treatment Recommendations", "pages/18_Treatment_Recommendations.py"),
        ("Medical Report Analysis", "pages/19_Medical_Report_Analysis.py"),
        ("Emergency Alerts", "pages/25_Emergency_Alerts.py"),
        ("Reports", "pages/24_Reporting.py"),
        ("AI Assistant", "pages/26_AI_Chatbot.py"),
    ],
    "doctor": [
        ("Dashboard", "pages/11_Doctor_Dashboard.py"),
        ("Patient Records", "pages/9_View_Patient_Records.py"),
        ("Appointments", "pages/14_Appointment_Management.py"),
        ("Treatment Plans", "pages/18_Treatment_Recommendations.py"),
        ("OCR Reports", "pages/19_Medical_Report_Analysis.py"),
        ("Predictions", "pages/15_Disease_Prediction.py"),
        ("Resource Requests", "pages/20_Resource_Management.py"),
        ("Bed Requests", "pages/21_Bed_Management.py"),
        ("Staff Schedule", "pages/22_Staff_Scheduling.py"),
        ("Emergency Alerts", "pages/25_Emergency_Alerts.py"),
        ("Reports", "pages/24_Reporting.py"),
        ("AI Assistant", "pages/26_AI_Chatbot.py"),
    ],
    "admin": [
        ("Dashboard", "pages/3_Admin_Login.py"),
        ("Patient Management", "pages/9_View_Patient_Records.py"),
        ("Doctor Management", "pages/12_Doctor_Profile_Management.py"),
        ("Resource Management", "pages/20_Resource_Management.py"),
        ("Bed Management", "pages/21_Bed_Management.py"),
        ("Staff Scheduling", "pages/22_Staff_Scheduling.py"),
        ("Analytics", "pages/23_Master_Analytics_Dashboard.py"),
        ("Reporting", "pages/24_Reporting.py"),
        ("Emergency Alerts", "pages/25_Emergency_Alerts.py"),
        ("AI Assistant", "pages/26_AI_Chatbot.py"),
    ],
}

ROLE_NAV_GROUPS = {
    "patient": [
        ("Care Hub", ["Dashboard", "Profile", "Appointments"]),
        ("AI Health", ["Disease Prediction", "Outcome Prediction", "Treatment Recommendations", "Medical Report Analysis"]),
        ("Support", ["Emergency Alerts", "Reports", "AI Assistant"]),
    ],
    "doctor": [
        ("Clinical Hub", ["Dashboard", "Patient Records", "Appointments"]),
        ("AI Care", ["Predictions", "Treatment Plans", "OCR Reports"]),
        ("Operations", ["Resource Requests", "Bed Requests", "Staff Schedule", "Emergency Alerts", "Reports", "AI Assistant"]),
    ],
    "admin": [
        ("Command Center", ["Dashboard", "Analytics", "Emergency Alerts"]),
        ("People", ["Patient Management", "Doctor Management", "Staff Scheduling"]),
        ("Operations", ["Resource Management", "Bed Management", "Reporting", "AI Assistant"]),
    ],
}

ROLE_DESCRIPTIONS = {
    "patient": "Personal care workspace",
    "doctor": "Clinical operations workspace",
    "admin": "Hospital command workspace",
}

ROLE_ACCENTS = {
    "patient": "#0e7490",
    "doctor": "#2563eb",
    "admin": "#7c3aed",
}


def _apply_plotly_defaults() -> None:
    """Configure Plotly defaults when the library is available."""
    try:
        import plotly.express as px
        import plotly.io as pio
    except ImportError:
        return

    px.defaults.template = "plotly_white"
    px.defaults.color_discrete_sequence = [
        "#0e7490",
        "#2563eb",
        "#14b8a6",
        "#8b5cf6",
        "#f59e0b",
        "#ef4444",
        "#64748b",
    ]
    pio.templates["healthcare_saas"] = pio.templates["plotly_white"]
    pio.templates["healthcare_saas"].layout.update(
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#172033"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#ffffff",
        colorway=px.defaults.color_discrete_sequence,
        margin={"l": 28, "r": 22, "t": 56, "b": 34},
        hoverlabel={"bgcolor": "#0f172a", "font_color": "#ffffff", "bordercolor": "#0f172a"},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        xaxis={"gridcolor": "#e7edf4", "zerolinecolor": "#e7edf4"},
        yaxis={"gridcolor": "#e7edf4", "zerolinecolor": "#e7edf4"},
    )
    px.defaults.template = "healthcare_saas"


def _design_css() -> str:
    """Return the global application design system CSS."""
    return """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        :root {
            --hc-bg: #f4f8fb;
            --hc-surface: #ffffff;
            --hc-surface-soft: #f8fbfd;
            --hc-border: #dce7ef;
            --hc-text: #172033;
            --hc-muted: #64748b;
            --hc-primary: #0e7490;
            --hc-primary-dark: #155e75;
            --hc-success: #0f9f7a;
            --hc-warning: #d97706;
            --hc-danger: #dc2626;
            --hc-shadow: 0 18px 45px rgba(23, 32, 51, 0.08);
            --hc-radius: 8px;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', 'Segoe UI', sans-serif;
        }

        .stApp {
            color: var(--hc-text);
            background:
                radial-gradient(circle at 12% 8%, rgba(20, 184, 166, 0.16), transparent 30%),
                linear-gradient(135deg, #f6fbff 0%, #eef7f9 48%, #f8fbfd 100%);
        }

        header[data-testid="stHeader"] {
            background: rgba(246, 251, 255, 0.78);
            backdrop-filter: blur(18px);
            border-bottom: 1px solid rgba(220, 231, 239, 0.7);
        }

        #MainMenu, footer, [data-testid="stDecoration"], [data-testid="stStatusWidget"] {
            visibility: hidden;
            height: 0;
        }

        .block-container {
            max-width: 1440px;
            padding: 2.4rem 2.6rem 4rem;
        }

        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0f2235 0%, #123744 52%, #0e4f58 100%);
            border-right: 0;
            box-shadow: 8px 0 30px rgba(15, 34, 53, 0.16);
            visibility: visible !important;
        }

        section[data-testid="stSidebar"] {
            visibility: visible !important;
        }

        [data-testid="collapsedControl"] {
            display: flex !important;
            visibility: visible !important;
            opacity: 1 !important;
            pointer-events: auto !important;
        }

        [data-testid="stSidebar"] * {
            color: #eaf6f8;
        }

        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
        [data-testid="stSidebar"] .stCaptionContainer {
            color: rgba(234, 246, 248, 0.72);
        }

        [data-testid="stSidebar"] hr {
            border-color: rgba(234, 246, 248, 0.15);
            margin: 1rem 0;
        }

        [data-testid="stSidebar"] a,
        [data-testid="stSidebar"] [data-testid="stPageLink"] a {
            border-radius: 8px;
            color: #f8fdff;
            font-weight: 650;
            padding: 0.48rem 0.66rem;
            transition: all 160ms ease;
        }

        [data-testid="stSidebar"] a:hover {
            background: rgba(255, 255, 255, 0.13);
            color: #ffffff;
            transform: translateX(2px);
        }

        h1, h2, h3 {
            color: var(--hc-text);
            letter-spacing: 0;
        }

        h1 {
            font-size: clamp(2rem, 3vw, 3.2rem);
            line-height: 1.05;
            font-weight: 800;
            margin-bottom: 0.4rem;
        }

        h2 {
            font-size: 1.45rem;
            font-weight: 750;
            margin-top: 1.1rem;
        }

        h3 {
            font-size: 1.1rem;
            font-weight: 720;
        }

        p, label, .stMarkdown, .stCaptionContainer {
            color: var(--hc-muted);
        }

        div[data-testid="stMetric"],
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: rgba(255, 255, 255, 0.92);
            border: 1px solid rgba(220, 231, 239, 0.9);
            border-radius: var(--hc-radius);
            box-shadow: var(--hc-shadow);
        }

        div[data-testid="stMetric"] {
            padding: 1rem 1.05rem;
            min-height: 112px;
        }

        div[data-testid="stMetric"] label {
            color: #64748b;
            font-size: 0.82rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }

        div[data-testid="stMetricValue"] {
            color: var(--hc-text);
            font-weight: 800;
            font-size: 1.7rem;
        }

        .stButton > button,
        .stDownloadButton > button,
        button[kind="primary"],
        [data-testid="stFormSubmitButton"] button {
            border-radius: 8px;
            border: 1px solid rgba(14, 116, 144, 0.18);
            background: linear-gradient(135deg, #0f766e 0%, #0e7490 100%) !important;
            background-color: #0f766e !important;
            color: #ffffff !important;
            font-weight: 700;
            min-height: 2.65rem;
            box-shadow: 0 12px 24px rgba(14, 116, 144, 0.18);
        }

        .stButton > button:hover,
        .stDownloadButton > button:hover,
        button[kind="primary"]:hover,
        [data-testid="stFormSubmitButton"] button:hover {
            border-color: rgba(14, 116, 144, 0.35);
            background: linear-gradient(135deg, #115e59 0%, #155e75 100%) !important;
            background-color: #115e59 !important;
            color: #ffffff !important;
            transform: translateY(-1px);
        }

        .stButton > button:focus,
        .stDownloadButton > button:focus,
        button[kind="primary"]:focus,
        [data-testid="stFormSubmitButton"] button:focus {
            color: #ffffff !important;
            box-shadow: 0 0 0 3px rgba(15, 118, 110, 0.28), 0 12px 24px rgba(14, 116, 144, 0.18);
        }

        .stButton > button *,
        .stDownloadButton > button *,
        button[kind="primary"] *,
        [data-testid="stFormSubmitButton"] button * {
            color: #ffffff !important;
            font-weight: 700 !important;
        }

        .stButton > button:hover *,
        .stDownloadButton > button:hover *,
        button[kind="primary"]:hover *,
        [data-testid="stFormSubmitButton"] button:hover *,
        .stButton > button:focus *,
        .stDownloadButton > button:focus *,
        button[kind="primary"]:focus *,
        [data-testid="stFormSubmitButton"] button:focus * {
            color: #ffffff !important;
        }

        .stButton > button:disabled,
        .stDownloadButton > button:disabled,
        button[kind="primary"]:disabled,
        [data-testid="stFormSubmitButton"] button:disabled {
            background: #5aa39e !important;
            color: #ffffff !important;
            opacity: 0.72;
            box-shadow: none;
        }

        .stButton > button:disabled *,
        .stDownloadButton > button:disabled *,
        button[kind="primary"]:disabled *,
        [data-testid="stFormSubmitButton"] button:disabled * {
            color: #ffffff !important;
            font-weight: 700 !important;
        }

        .stTextInput input,
        .stTextArea textarea,
        .stNumberInput input,
        .stDateInput input,
        div[data-baseweb="select"] > div {
            border-radius: 8px;
            border-color: #d9e6ee;
            background: #fbfdff;
        }

        .stTabs [data-baseweb="tab-list"] {
            gap: 0.35rem;
            border-bottom: 1px solid var(--hc-border);
        }

        .stTabs [data-baseweb="tab"] {
            border-radius: 8px 8px 0 0;
            color: var(--hc-muted);
            font-weight: 700;
            padding: 0.75rem 1rem;
        }

        .stTabs [aria-selected="true"] {
            background: #ffffff;
            color: var(--hc-primary);
            border: 1px solid var(--hc-border);
            border-bottom-color: #ffffff;
        }

        [data-testid="stDataFrame"],
        .js-plotly-plot {
            border-radius: var(--hc-radius);
            overflow: hidden;
            border: 1px solid rgba(220, 231, 239, 0.9);
            box-shadow: 0 14px 34px rgba(23, 32, 51, 0.06);
            background: #ffffff;
        }

        div[data-testid="stAlert"] {
            border-radius: 8px;
            border: 1px solid rgba(220, 231, 239, 0.9);
        }

        .hc-hero {
            border: 1px solid rgba(220, 231, 239, 0.86);
            border-radius: 8px;
            background:
                linear-gradient(135deg, rgba(255, 255, 255, 0.96), rgba(240, 250, 251, 0.94)),
                linear-gradient(135deg, rgba(14, 116, 144, 0.12), rgba(15, 159, 122, 0.1));
            box-shadow: var(--hc-shadow);
            padding: 1.35rem 1.45rem;
            margin-bottom: 1.25rem;
        }

        .hc-eyebrow {
            color: var(--hc-primary);
            font-size: 0.77rem;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            margin-bottom: 0.35rem;
        }

        .hc-hero h1 {
            margin: 0;
        }

        .hc-hero p {
            max-width: 820px;
            margin: 0.55rem 0 0;
            font-size: 1rem;
            color: #526276;
        }

        .hc-card {
            background: rgba(255, 255, 255, 0.94);
            border: 1px solid rgba(220, 231, 239, 0.9);
            border-radius: 8px;
            box-shadow: var(--hc-shadow);
            padding: 1.1rem;
            min-height: 128px;
        }

        .hc-card-title {
            color: var(--hc-text);
            font-weight: 800;
            font-size: 1rem;
            margin-bottom: 0.35rem;
        }

        .hc-card-copy {
            color: var(--hc-muted);
            font-size: 0.9rem;
            line-height: 1.45;
            margin-bottom: 0.8rem;
        }

        .hc-kpi {
            min-height: 124px;
            border-radius: 8px;
            padding: 1rem;
            background: linear-gradient(180deg, #ffffff 0%, #f8fbfd 100%);
            border: 1px solid rgba(220, 231, 239, 0.95);
            box-shadow: var(--hc-shadow);
        }

        .hc-kpi-label {
            color: #64748b;
            font-size: 0.78rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }

        .hc-kpi-value {
            color: var(--hc-text);
            font-size: 1.75rem;
            font-weight: 850;
            margin-top: 0.35rem;
        }

        .hc-kpi-note {
            color: #708196;
            font-size: 0.85rem;
            margin-top: 0.35rem;
        }

        .hc-sidebar-brand {
            padding: 0.75rem 0.35rem 0.35rem;
        }

        .hc-sidebar-logo {
            width: 42px;
            height: 42px;
            border-radius: 8px;
            display: grid;
            place-items: center;
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.22);
            color: #ffffff;
            font-weight: 900;
            font-size: 1.35rem;
            margin-bottom: 0.8rem;
        }

        .hc-sidebar-title {
            color: #ffffff;
            font-weight: 850;
            font-size: 1.1rem;
        }

        .hc-sidebar-user {
            background: rgba(255, 255, 255, 0.12);
            border: 1px solid rgba(255, 255, 255, 0.16);
            border-radius: 8px;
            padding: 0.8rem;
            margin: 0.9rem 0;
        }

        .hc-sidebar-name {
            color: #ffffff;
            font-weight: 800;
            font-size: 0.95rem;
        }

        .hc-sidebar-role,
        .hc-nav-group {
            color: rgba(234, 246, 248, 0.72);
            font-size: 0.75rem;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        div[data-testid="stPopover"] {
            position: fixed;
            right: 1.25rem;
            bottom: 1.15rem;
            z-index: 999999;
        }

        div[data-testid="stPopover"] > button,
        div[data-testid="stPopover"] button[kind="secondary"] {
            min-height: 3.35rem;
            border-radius: 999px;
            padding: 0.75rem 1rem;
            border: 1px solid rgba(255, 255, 255, 0.72);
            background: linear-gradient(135deg, #0f766e 0%, #0e7490 100%) !important;
            background-color: #0f766e !important;
            color: #ffffff !important;
            font-weight: 850;
            box-shadow: 0 18px 42px rgba(14, 116, 144, 0.36);
        }

        div[data-testid="stPopover"] > button:hover,
        div[data-testid="stPopover"] button[kind="secondary"]:hover {
            border-color: #ffffff;
            background: linear-gradient(135deg, #115e59 0%, #155e75 100%) !important;
            background-color: #115e59 !important;
            color: #ffffff !important;
            transform: translateY(-2px);
            box-shadow: 0 22px 52px rgba(14, 116, 144, 0.42);
        }

        div[data-testid="stPopover"] > button *,
        div[data-testid="stPopover"] button[kind="secondary"] *,
        div[data-testid="stPopover"] > button:hover *,
        div[data-testid="stPopover"] button[kind="secondary"]:hover * {
            color: #ffffff !important;
            font-weight: 700 !important;
        }

        div[data-testid="stPopoverBody"] {
            width: min(410px, calc(100vw - 1.5rem));
            max-height: min(680px, calc(100vh - 6.5rem));
            overflow: hidden;
            padding: 0;
            border-radius: 16px;
            border: 1px solid rgba(220, 231, 239, 0.95);
            box-shadow: 0 26px 80px rgba(15, 34, 53, 0.22);
            background: #ffffff;
        }

        .hc-chat-max div[data-testid="stPopoverBody"] {
            width: min(620px, calc(100vw - 1.5rem));
        }

        .hc-chat-shell {
            background: #ffffff;
            border-radius: 16px;
            overflow: hidden;
        }

        .hc-chat-header {
            padding: 1rem 1.05rem;
            background: linear-gradient(135deg, #0f2235 0%, #0e7490 55%, #0f9f7a 100%);
            color: #ffffff;
        }

        .hc-chat-title-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
        }

        .hc-chat-avatar {
            width: 38px;
            height: 38px;
            border-radius: 999px;
            display: inline-grid;
            place-items: center;
            background: rgba(255, 255, 255, 0.18);
            border: 1px solid rgba(255, 255, 255, 0.28);
            color: #ffffff;
            font-weight: 900;
            margin-right: 0.6rem;
        }

        .hc-chat-title {
            color: #ffffff;
            font-weight: 850;
            font-size: 1rem;
        }

        .hc-chat-subtitle {
            color: rgba(255, 255, 255, 0.76);
            font-size: 0.78rem;
            font-weight: 650;
            margin-top: 0.15rem;
        }

        .hc-chat-badge {
            min-width: 28px;
            height: 28px;
            border-radius: 999px;
            display: inline-grid;
            place-items: center;
            background: #f59e0b;
            color: #ffffff;
            font-size: 0.78rem;
            font-weight: 850;
            padding: 0 0.45rem;
        }

        .hc-chat-body {
            max-height: 365px;
            overflow-y: auto;
            padding: 0.85rem;
            background:
                linear-gradient(180deg, rgba(244, 248, 251, 0.92), rgba(255, 255, 255, 0.98));
            border-bottom: 1px solid #dce7ef;
        }

        .hc-chat-empty {
            padding: 0.9rem;
            border-radius: 12px;
            background: #f8fbfd;
            border: 1px solid #dce7ef;
            color: #526276;
            font-size: 0.9rem;
            line-height: 1.45;
        }

        .hc-chat-tools {
            padding: 0.75rem 0.85rem 0.2rem;
            background: #ffffff;
        }

        .hc-chat-input {
            padding: 0 0.85rem 0.85rem;
            background: #ffffff;
        }

        .hc-chat-suggestion {
            color: #0e7490;
            font-size: 0.78rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 0.45rem;
        }

        .hc-chat-shell [data-testid="stChatMessage"] {
            border-radius: 14px;
            padding: 0.55rem 0.65rem;
            margin-bottom: 0.55rem;
            box-shadow: none;
        }

        .hc-chat-shell [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
            background: #e9f8f6;
        }

        .hc-chat-shell [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) {
            background: #ffffff;
            border: 1px solid #dce7ef;
        }

        @media (max-width: 900px) {
            .block-container {
                padding: 1.4rem 1rem 3rem;
            }

            .hc-hero {
                padding: 1.05rem;
            }

            div[data-testid="stPopover"] {
                right: 0.75rem;
                bottom: 0.75rem;
            }
        }
        </style>
        """


def enforce_page_access(allowed_roles: set[str] | None = None, allow_unauthenticated: bool = False) -> dict[str, str] | None:
    """Redirect users away from pages their role is not allowed to access."""
    if allowed_roles is None:
        return None

    from utils.auth import get_current_user

    current_user = get_current_user()
    if current_user is None:
        if allow_unauthenticated:
            return None
        st.warning("Please sign in to continue.")
        st.switch_page("app.py")

    if current_user.get("role") not in allowed_roles:
        st.warning("You are not authorized to access that page.")
        st.switch_page("app.py")

    return current_user


def configure_page(
    title: str = "Healthcare AI System",
    allowed_roles: set[str] | None = None,
    allow_unauthenticated: bool = False,
) -> dict[str, str] | None:
    """Apply consistent Streamlit page configuration and optional role guard."""
    st.set_page_config(
        page_title=title,
        page_icon="+",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    try:
        from utils.deployment import ensure_runtime_environment

        st.session_state.setdefault("deployment_startup_checks", ensure_runtime_environment())
    except Exception as exc:
        st.warning(f"Startup validation could not complete: {exc}")
    _apply_plotly_defaults()
    st.markdown(_design_css(), unsafe_allow_html=True)
    return enforce_page_access(allowed_roles, allow_unauthenticated)


def page_header(title: str, subtitle: str, eyebrow: str = "Healthcare OS") -> None:
    """Render a polished page header."""
    st.markdown(
        f"""
        <div class="hc-hero">
            <div class="hc-eyebrow">{eyebrow}</div>
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def metric_cards(cards: list[tuple[str, object, str]], columns: int = 4) -> None:
    """Render custom KPI cards in responsive Streamlit columns."""
    cols = st.columns(columns)
    for index, (label, value, note) in enumerate(cards):
        with cols[index % columns]:
            st.markdown(
                f"""
                <div class="hc-kpi">
                    <div class="hc-kpi-label">{label}</div>
                    <div class="hc-kpi-value">{value}</div>
                    <div class="hc-kpi-note">{note}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def action_card(title: str, copy: str, page_path: str, label: str) -> None:
    """Render a short action card followed by a Streamlit page link."""
    st.markdown(
        f"""
        <div class="hc-card">
            <div class="hc-card-title">{title}</div>
            <div class="hc-card-copy">{copy}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.page_link(page_path, label=label)


def style_plotly_chart(fig):
    """Apply healthcare SaaS chart polish to an existing Plotly figure."""
    fig.update_layout(
        template="healthcare_saas",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#172033"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#ffffff",
        margin={"l": 28, "r": 22, "t": 56, "b": 34},
        title={"font": {"size": 18, "color": "#172033"}, "x": 0.02, "xanchor": "left"},
        hoverlabel={"bgcolor": "#0f172a", "font_color": "#ffffff", "bordercolor": "#0f172a"},
    )
    fig.update_xaxes(showgrid=True, gridcolor="#e7edf4", zerolinecolor="#e7edf4")
    fig.update_yaxes(showgrid=True, gridcolor="#e7edf4", zerolinecolor="#e7edf4")
    return fig


def _chatbot_state_key(user: dict[str, str], name: str) -> str:
    """Return a stable session key for the floating chatbot."""
    return f"floating_chatbot_{user.get('id', 'anonymous')}_{name}"


def _handle_floating_chat_prompt(prompt: str, user: dict[str, str], mode: str) -> None:
    """Generate and persist a chat response using the existing chatbot engine."""
    if not prompt.strip():
        return

    response, mode_used = get_response(prompt.strip(), user, mode)
    save_chat(user, prompt.strip(), response, mode_used)
    unread_key = _chatbot_state_key(user, "unread")
    st.session_state[unread_key] = int(st.session_state.get(unread_key, 0)) + 1


def render_floating_chatbot(user: dict[str, str]) -> None:
    """Render the global bottom-right healthcare chatbot widget."""
    unread_key = _chatbot_state_key(user, "unread")
    mode_key = _chatbot_state_key(user, "mode")
    prompt_key = _chatbot_state_key(user, "prompt")
    wide_key = _chatbot_state_key(user, "wide")

    st.session_state.setdefault(unread_key, 0)
    st.session_state.setdefault(mode_key, "Rule-Based Mode")
    st.session_state.setdefault(wide_key, False)

    unread = int(st.session_state.get(unread_key, 0))
    history = load_chat_history(user)
    label = f"+ Care Assistant"
    if unread:
        label = f"+ Care Assistant  {unread}"

    if st.session_state.get(wide_key):
        st.markdown('<div class="hc-chat-max"></div>', unsafe_allow_html=True)

    with st.popover(label, use_container_width=False):
        st.session_state[unread_key] = 0
        st.markdown(
            f"""
            <div class="hc-chat-shell">
                <div class="hc-chat-header">
                    <div class="hc-chat-title-row">
                        <div>
                            <span class="hc-chat-avatar">+</span>
                            <span class="hc-chat-title">Care Assistant</span>
                            <div class="hc-chat-subtitle">{user.get("role", "user").title()} support - online now</div>
                        </div>
                        <div class="hc-chat-badge">{len(history)}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tool_cols = st.columns([1, 1, 1])
        st.session_state[wide_key] = tool_cols[0].toggle("Maximize", value=bool(st.session_state.get(wide_key)), key=f"{wide_key}_toggle")
        if tool_cols[1].button("Minimize", key=_chatbot_state_key(user, "minimize"), use_container_width=True):
            st.rerun()
        if tool_cols[2].button("Clear", key=_chatbot_state_key(user, "clear"), use_container_width=True):
            clear_chat_history(user)
            st.session_state[unread_key] = 0
            st.rerun()

        mode = st.radio(
            "Chat mode",
            ["Rule-Based Mode", "OpenAI API Mode"],
            index=0 if st.session_state.get(mode_key) == "Rule-Based Mode" else 1,
            horizontal=True,
            key=mode_key,
        )

        with st.container(height=365):
            if not history:
                st.markdown(
                    """
                    <div class="hc-chat-empty">
                        Hi, I can help explain predictions, reports, appointments, resources, alerts, and next steps. 
                        I keep answers role-aware and preserve this conversation for your account.
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            for item in history[-12:]:
                with st.chat_message("user"):
                    st.write(item.get("message", ""))
                with st.chat_message("assistant"):
                    st.write(item.get("response", ""))
                    st.caption(f"Mode: {item.get('mode', 'Rule-Based Mode')}")

        st.markdown('<div class="hc-chat-suggestion">Quick prompts</div>', unsafe_allow_html=True)
        suggestion_cols = st.columns(2)
        for index, question in enumerate(SUGGESTED_QUESTIONS[:4]):
            if suggestion_cols[index % 2].button(question, key=_chatbot_state_key(user, f"suggestion_{index}"), use_container_width=True):
                with st.spinner("Care Assistant is typing..."):
                    time.sleep(0.25)
                    _handle_floating_chat_prompt(question, user, mode)
                st.rerun()

        with st.form(_chatbot_state_key(user, "form"), clear_on_submit=True):
            prompt = st.text_area(
                "Message",
                placeholder="Ask about symptoms, predictions, appointments, reports, resources, or system navigation",
                height=82,
                key=prompt_key,
            )
            submitted = st.form_submit_button("Send", type="primary", use_container_width=True)

        if submitted:
            with st.spinner("Care Assistant is typing..."):
                time.sleep(0.25)
                _handle_floating_chat_prompt(prompt, user, mode)
            st.rerun()

        st.page_link("pages/26_AI_Chatbot.py", label="Open full assistant page")


def _active_notifications(user: dict[str, str]) -> list[dict[str, object]]:
    """Return role-aware global notifications for the sidebar."""
    alerts = load_json("emergency_alerts.json", default=[])
    resources = load_json("resources.json", default={})
    beds = load_json("beds.json", default={})
    notifications: list[dict[str, object]] = []

    for alert in alerts if isinstance(alerts, list) else []:
        if alert.get("status") == "Resolved":
            continue
        if user.get("role") == "patient" and alert.get("patient_user_id") not in {user.get("id"), "", None}:
            continue
        notifications.append(
            {
                "level": alert.get("level", "Medium"),
                "title": alert.get("title") or alert.get("condition") or "Emergency alert",
                "created_at": alert.get("created_at", ""),
            }
        )

    if user.get("role") == "admin" and isinstance(resources, dict):
        for resource in resources.get("resources", []):
            total = int(resource.get("total", 0) or 0)
            allocated = int(resource.get("allocated", 0) or 0)
            available = max(0, total - allocated)
            critical = int(resource.get("critical_threshold", 0) or 0)
            if total and available <= critical:
                notifications.append(
                    {
                        "level": "Critical",
                        "title": f"{resource.get('name', 'Resource')} is critically low",
                        "created_at": "",
                    }
                )

    if user.get("role") == "admin" and isinstance(beds, dict):
        bed_rows = beds.get("beds", [])
        if bed_rows:
            occupied = len([bed for bed in bed_rows if bed.get("status") == "Occupied"])
            utilization = round((occupied / len(bed_rows)) * 100, 1)
            if utilization >= 90:
                notifications.append({"level": "Critical", "title": f"Bed occupancy at {utilization}%", "created_at": ""})

    return notifications[:8]


def _recent_activity(user: dict[str, str]) -> list[dict[str, str]]:
    """Build a concise role-aware recent activity feed."""
    role = user.get("role")
    user_id = user.get("id")
    rows: list[dict[str, str]] = []

    appointments = load_json("appointments.json", default=[])
    for item in appointments if isinstance(appointments, list) else []:
        if role == "patient" and item.get("patient_user_id") != user_id:
            continue
        if role == "doctor" and item.get("doctor_user_id") != user_id:
            continue
        rows.append(
            {
                "when": str(item.get("updated_at") or item.get("created_at") or item.get("appointment_date") or ""),
                "label": f"Appointment {item.get('status', 'updated')}",
            }
        )

    predictions = load_json("predictions.json", default=[])
    for item in predictions if isinstance(predictions, list) else []:
        if role == "patient" and item.get("created_by") != user_id:
            continue
        rows.append({"when": str(item.get("created_at", "")), "label": "Disease prediction saved"})

    reports = load_json("report_analysis.json", default=[])
    for item in reports if isinstance(reports, list) else []:
        if role == "patient" and item.get("uploaded_by") != user_id:
            continue
        rows.append({"when": str(item.get("created_at", "")), "label": "Medical report analyzed"})

    alerts = load_json("emergency_alerts.json", default=[])
    for item in alerts if isinstance(alerts, list) else []:
        if role == "patient" and item.get("patient_user_id") not in {user_id, "", None}:
            continue
        rows.append({"when": str(item.get("created_at", "")), "label": f"Alert {item.get('level', 'created')}"})

    return sorted(rows, key=lambda row: row["when"], reverse=True)[:6]


def render_sidebar_user(user: dict[str, str]) -> None:
    """Render current user context, role navigation, and logout controls."""
    with st.sidebar:
        role = user.get("role", "")
        nav_items = dict(ROLE_NAV_ITEMS.get(role, []))
        st.markdown(
            """
            <div class="hc-sidebar-brand">
                <div class="hc-sidebar-logo">+</div>
                <div class="hc-sidebar-title">CareFlow AI</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
            <div class="hc-sidebar-user">
                <div class="hc-sidebar-name">{user.get("name", "Unknown user")}</div>
                <div class="hc-sidebar-role">{ROLE_DESCRIPTIONS.get(role, "Healthcare workspace")}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        search = st.text_input(
            "Search navigation",
            placeholder="Search pages",
            key=f"global_nav_search_{user.get('id', 'guest')}",
            label_visibility="collapsed",
        ).strip()

        st.page_link("app.py", label="Home")
        if search:
            matches = [(label, path) for label, path in ROLE_NAV_ITEMS.get(role, []) if search.lower() in label.lower()]
            st.markdown('<div class="hc-nav-group">Search Results</div>', unsafe_allow_html=True)
            if matches:
                for label, page_path in matches:
                    st.page_link(page_path, label=label)
            else:
                st.caption("No matching role pages.")
        else:
            for group, labels in ROLE_NAV_GROUPS.get(role, []):
                st.markdown(f'<div class="hc-nav-group">{group}</div>', unsafe_allow_html=True)
                for label in labels:
                    page_path = nav_items.get(label)
                    if page_path:
                        st.page_link(page_path, label=label)

        notifications = _active_notifications(user)
        st.divider()
        st.markdown('<div class="hc-nav-group">Notifications</div>', unsafe_allow_html=True)
        if notifications:
            for item in notifications[:3]:
                st.warning(f"{item.get('level', 'Alert')}: {item.get('title', 'Notification')}")
        else:
            st.caption("No active notifications.")

        with st.expander("Recent activity", expanded=False):
            activity = _recent_activity(user)
            if activity:
                for item in activity:
                    st.caption(f"{item['label']}  {item['when'][:10]}")
            else:
                st.caption("No recent activity yet.")

        st.divider()
        if st.button("Logout", type="secondary", use_container_width=True):
            logout()
            st.rerun()

    render_floating_chatbot(user)
