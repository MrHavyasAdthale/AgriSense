"""Sensor reading validation (spec 3.5, M5, guardrail G4)."""
from typing import Any

from app.services.rules import load_rules


def find_invalid_fields(values: dict[str, Any], ranges: dict[str, dict] | None = None) -> list[str]:
    """Return the names of fields that are outside their valid range.

    Missing values (None) are not invalid: a sensor may not report every field.
    Non-numeric values are invalid.
    """
    ranges = ranges if ranges is not None else load_rules("valid_ranges")
    invalid: list[str] = []
    for field, bounds in ranges.items():
        value = values.get(field)
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            invalid.append(field)
            continue
        if number != number or not (bounds["min"] <= number <= bounds["max"]):  # NaN check
            invalid.append(field)
    return invalid
