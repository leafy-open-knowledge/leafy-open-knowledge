"""JSON Schema validation for Leafy Open Knowledge records."""

from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


def schema_path() -> Path:
    """Return the packaged v1 observation schema path."""
    return Path(str(files("leafy_open_knowledge").joinpath("schemas/v1/observation.schema.json")))


def load_schema() -> dict[str, Any]:
    """Load the packaged observation schema."""
    with schema_path().open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_record(record: Any) -> list[str]:
    """Return validation errors; an empty list means the record is valid."""
    validator = Draft202012Validator(load_schema(), format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(record), key=lambda error: list(map(str, error.absolute_path)))
    return [
        f"{'/'.join(map(str, error.absolute_path)) or '<root>'}: {error.message}"
        for error in errors
    ]


def validate_file(path: str | Path) -> list[str]:
    """Load and validate a JSON file, returning readable errors."""
    file_path = Path(path)
    try:
        with file_path.open("r", encoding="utf-8") as handle:
            record = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        return [f"{file_path}: {error}"]
    return validate_record(record)
