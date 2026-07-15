from __future__ import annotations

from typing import Any

from app.domain.constants import REQUIRED_FIELDS
from app.domain.enums import DealCategory, InputMode, Priority


def validate_category(value: str) -> str:
    if value not in {item.value for item in DealCategory}:
        raise ValueError(f"Unsupported request category: {value}")
    return value


def validate_priority(value: str) -> str:
    if value not in {item.value for item in Priority}:
        raise ValueError(f"Unsupported request priority: {value}")
    return value


def validate_input_mode(value: str) -> str:
    if value not in {item.value for item in InputMode}:
        raise ValueError(f"Unsupported input mode: {value}")
    return value


def validate_required_fields(fields: dict[str, Any]) -> dict[str, Any]:
    missing = [field for field in REQUIRED_FIELDS if not fields.get(field)]
    if missing:
        raise ValueError(f"Required request fields are missing: {', '.join(missing)}")
    return fields

