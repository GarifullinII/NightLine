"""Compatibility facade for the dialog application service.

Implementations live in focused modules: ``manager``, ``session``, ``privacy``
and the extractor package. New code may import those modules directly.
"""

from app.application.manager import DialogManager
from app.application.privacy import fields_for_llm, format_confirmation_value, normalize_text, redact_pii_text, redact_pii_value
from app.application.session import DialogSession, parse_business_hours_status
from app.domain.constants import REQUIRED_FIELDS
from app.extractors.common import is_real_estate_related, is_specific_location
from app.extractors.deal import extract_deal_type
from app.extractors.location import extract_bare_location, extract_location, looks_like_location_answer, value_for_requested_field
from app.extractors.llm_updates import normalize_llm_update_value
from app.extractors.name import extract_name, normalize_name
from app.extractors.phone import extract_phone, looks_like_phone_answer, normalize_landline_national_number, normalize_local_landline_number, normalize_russian_phone
from app.extractors.time import extract_contact_time, normalize_contact_time
from app.extractors.urgency import extract_urgency, should_replace_urgency, urgency_score

__all__ = [
    "DialogManager", "DialogSession", "REQUIRED_FIELDS", "parse_business_hours_status",
    "normalize_text", "fields_for_llm", "format_confirmation_value", "redact_pii_text", "redact_pii_value",
    "extract_name", "normalize_name", "extract_phone", "looks_like_phone_answer",
    "normalize_landline_national_number", "normalize_local_landline_number", "normalize_russian_phone",
    "extract_contact_time", "normalize_contact_time", "extract_location", "extract_bare_location",
    "looks_like_location_answer", "value_for_requested_field", "extract_deal_type", "extract_urgency",
    "should_replace_urgency", "urgency_score", "normalize_llm_update_value", "is_real_estate_related",
    "is_specific_location",
]
