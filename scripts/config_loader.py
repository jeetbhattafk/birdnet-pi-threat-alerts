"""Configuration helpers for the BirdNET-Pi alert extension."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_json(path: str | Path) -> dict[str, Any]:
    """Load a JSON file and return it as a dictionary.

    Raises:
        FileNotFoundError: if the file does not exist.
        ValueError: if the JSON top-level value is not an object.
    """
    json_path = Path(path).expanduser().resolve()
    with json_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {json_path}")
    return data
