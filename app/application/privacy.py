from __future__ import annotations

import re
from typing import Any


def normalize_text(text: str) -> str:
    return " ".join(text.strip().split())


def fields_for_llm(fields: dict[str, Any], allow_pii: bool) -> dict[str, Any]:
    if allow_pii:
        return dict(fields)
    sanitized: dict[str, Any] = {}
    for key, value in fields.items():
        if key in {"client_name", "phone"}:
            sanitized[key] = "[redacted]" if value else None
        else:
            sanitized[key] = redact_pii_value(value, fields)
    return sanitized


def redact_pii_value(value: Any, fields: dict[str, Any]) -> Any:
    if isinstance(value, str):
        return redact_pii_text(value, fields)
    if isinstance(value, list):
        return [redact_pii_value(item, fields) for item in value]
    if isinstance(value, dict):
        return {key: redact_pii_value(item, fields) for key, item in value.items()}
    return value


def redact_pii_text(text: str, fields: dict[str, Any] | None = None) -> str:
    redacted = re.sub(r"(?<!\d)(?:\+7|8)[\s\-()]*\d{3}[\s\-()]*\d{3}[\s\-()]*\d{2}[\s\-()]*\d{2}(?!\d)", "[phone_redacted]", text)
    redacted = re.sub(r"(?<!\d)\d[\d\s\-()]{8,}\d(?!\d)", "[phone_redacted]", redacted)
    client_name = str((fields or {}).get("client_name") or "").strip()
    if client_name:
        redacted = re.sub(re.escape(client_name), "[name_redacted]", redacted, flags=re.IGNORECASE)
    return redacted


def format_confirmation_value(value: Any) -> str:
    text = str(value).strip()
    return text if len(text) <= 80 else text[:77].rstrip() + "..."

