"""Deployment readiness checks for Streamlit Community Cloud."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

from utils.constants import ASSETS_DIR, BASE_DIR, DATA_DIR, REPORTS_DIR
from utils.storage import save_json


GENERATED_REPORTS_DIR = REPORTS_DIR / "generated"
DATASET_DIR = BASE_DIR / "datasets"
MODELS_DIR = BASE_DIR / "models"

REQUIRED_DIRECTORIES = [
    DATA_DIR,
    REPORTS_DIR,
    GENERATED_REPORTS_DIR,
    ASSETS_DIR,
    DATASET_DIR,
    MODELS_DIR,
]

REQUIRED_JSON_DEFAULTS: dict[str, Any] = {
    "appointments.json": [],
    "beds.json": {"beds": [], "requests": [], "transactions": []},
    "chat_history.json": [],
    "doctors.json": [],
    "emergency_alerts.json": [],
    "outcomes.json": [],
    "patients.json": [],
    "predictions.json": [],
    "report_analysis.json": [],
    "resources.json": {"resources": [], "allocations": [], "requests": [], "transactions": []},
    "staff.json": {"staff": [], "shifts": [], "departments": [], "transactions": []},
    "treatment_recommendations.json": [],
    "users.json": [],
}

MODEL_FILES = [
    MODELS_DIR / "diabetes_model.pkl",
    MODELS_DIR / "heart_model.pkl",
    MODELS_DIR / "kidney_model.pkl",
    MODELS_DIR / "outcome_model.pkl",
]

OPTIONAL_IMPORTS = {
    "OCR image extraction": ["easyocr", "cv2", "PIL"],
    "PDF extraction": ["fitz"],
    "OpenAI chatbot mode": ["openai"],
    "Prophet bed forecast": ["prophet"],
}


def package_available(module_name: str) -> bool:
    """Return True when a module can be imported by name."""
    return importlib.util.find_spec(module_name) is not None


def ensure_runtime_environment() -> dict[str, list[str]]:
    """Create runtime folders/files and return deployment readiness findings."""
    created: list[str] = []
    warnings: list[str] = []

    for directory in REQUIRED_DIRECTORIES:
        if not directory.exists():
            directory.mkdir(parents=True, exist_ok=True)
            created.append(str(directory.relative_to(BASE_DIR)))
        else:
            directory.mkdir(parents=True, exist_ok=True)

    for filename, default in REQUIRED_JSON_DEFAULTS.items():
        path = DATA_DIR / filename
        if not path.exists() or path.stat().st_size == 0:
            save_json(filename, default)
            created.append(str(path.relative_to(BASE_DIR)))
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            warnings.append(f"{path.relative_to(BASE_DIR)} exists but is not valid JSON.")

    for model_path in MODEL_FILES:
        if not model_path.exists():
            warnings.append(f"{model_path.relative_to(BASE_DIR)} is missing. Prediction pages will use fallback scoring.")

    for label, modules in OPTIONAL_IMPORTS.items():
        missing = [module for module in modules if not package_available(module)]
        if missing:
            warnings.append(f"{label} optional dependency missing: {', '.join(missing)}.")

    return {"created": created, "warnings": warnings}


def deployment_summary() -> dict[str, object]:
    """Return a serializable readiness summary for audit pages and tests."""
    runtime = ensure_runtime_environment()
    return {
        "base_dir": str(BASE_DIR),
        "created": runtime["created"],
        "warnings": runtime["warnings"],
        "folders_ok": all(directory.exists() for directory in REQUIRED_DIRECTORIES),
        "json_files_ok": all((DATA_DIR / filename).exists() for filename in REQUIRED_JSON_DEFAULTS),
        "models_available": {path.name: path.exists() for path in MODEL_FILES},
        "optional_imports": {
            label: {module: package_available(module) for module in modules}
            for label, modules in OPTIONAL_IMPORTS.items()
        },
    }
