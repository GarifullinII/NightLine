from __future__ import annotations

from typing import Any

from app.application.privacy import normalize_text
from app.extractors.deal import extract_deal_type
from app.extractors.location import extract_location
from app.extractors.name import extract_name
from app.extractors.phone import extract_phone
from app.extractors.time import extract_contact_time
from app.extractors.urgency import extract_urgency


def normalize_llm_update_value(field: str, value: Any, phone_location: str | None = None) -> str | None:
    text = normalize_text(str(value))
    if not text:
        return None
    lower = text.lower()
    if field == "request_summary":
        from app.extractors.common import is_real_estate_related
        return text if len(text) >= 8 and is_real_estate_related(text) else None
    if field == "deal_type": return extract_deal_type(lower)
    if field == "property_location": return extract_location(text, allow_bare=True)
    if field == "urgency": return extract_urgency(lower)
    if field == "client_name": return extract_name(text, allow_bare_lowercase=True)
    if field == "phone": return extract_phone(text, phone_location)
    if field == "preferred_contact_time": return extract_contact_time(lower)
    return None

__all__ = ["normalize_llm_update_value"]
