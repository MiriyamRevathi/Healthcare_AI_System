"""JSON storage helpers for the no-database application."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from utils.constants import DATA_DIR


def data_path(filename: str) -> Path:
    """Return an absolute path inside the data directory."""
    if Path(filename).name != filename:
        raise ValueError("Only simple JSON filenames are allowed.")
    if not filename.endswith(".json"):
        raise ValueError("Data files must use the .json extension.")
    return DATA_DIR / filename


def load_json(filename: str, default: Any) -> Any:
    """Load JSON data, returning the supplied default for empty files."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = data_path(filename)
    if not path.exists() or path.stat().st_size == 0:
        save_json(filename, default)
        return default

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError:
        return default


def save_json(filename: str, payload: Any) -> None:
    """Persist JSON data with stable formatting."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = data_path(filename)
    with path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2, sort_keys=True)
        file.write("\n")
