from __future__ import annotations

import re

from app.extractors.common import is_real_estate_related, is_specific_location, is_uncertain_location_answer
from app.extractors.phone import extract_phone


def extract_location(text: str, allow_bare: bool = False) -> str | None:
    match = re.search(
        r"(?:в|на|под|около|возле|рядом\s+с|недалеко\s+от|по адресу|район|город)\s+([А-ЯЁA-Zа-яёa-z0-9 ,\.\-]{4,60})",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        value = match.group(0).strip(" .")
    elif allow_bare:
        value = extract_bare_location(text)
        if not value:
            return None
    else:
        return None
    value = clean_location_value(value)
    blacklist = ["в нерабочее", "в любое", "в ближайший", "насколько срочно", "утром", "вечером", "днем", "ночью", "ранним", "рано", "телефон", "номер"]
    if any(item in value.lower() for item in blacklist) or extract_phone(value):
        return None
    return value if is_specific_location(value) else None


def extract_bare_location(text: str) -> str | None:
    cleaned = clean_location_value(text)
    if not cleaned or is_uncertain_location_answer(cleaned.lower()):
        return None
    blocked = ["сделк", "сопровод", "покуп", "прод", "аренд", "ипотек", "документ", "доки", "провер", "телефон", "номер", "связ", "специалист"]
    if any(marker in cleaned.lower() for marker in blocked):
        return None
    question_word_pattern = r"\b(?:какой|какая|какие|что|где(?!-то)|как|почему|зачем)\b"
    if re.search(question_word_pattern, cleaned.lower()):
        cleaned = re.split(question_word_pattern, cleaned, maxsplit=1, flags=re.IGNORECASE)[0].strip(" ,.?" )
    return cleaned or None


def clean_location_value(value: str) -> str:
    cleaned = value.strip(" .")
    cleaned = re.sub(r"^(?:где-то|где\s+то|примерно|ориентировочно)\s+", "", cleaned, flags=re.IGNORECASE).strip(" ,.")
    cleaned = re.split(r"(?:,\s*|\s+)(?:но|и|а|нужно|надо|хочу|хотим|нужна|нужен)\b", cleaned, maxsplit=1, flags=re.IGNORECASE)[0].strip(" ,.")
    cleaned = re.split(r"\s+\b(?:какой|какая|какие|что|где(?!-то)|как|почему|зачем)\b", cleaned, maxsplit=1, flags=re.IGNORECASE)[0].strip(" ,.?" )
    cleaned = re.split(r"\s+\b(?:до|после|с|к|около|примерно|ближе\s+к)\s+(?:\d{1,2}(?::\d{2})?|обеда|вечеру|утра|утру)\b", cleaned, maxsplit=1, flags=re.IGNORECASE)[0].strip(" ,.?" )
    cleaned = re.split(r"\s+\b(?:утром|днем|днём|вечером|ночью|ранним\s+утром|рано\s+утром|после\s+обеда|до\s+обеда|в\s+первой\s+половине\s+дня|во\s+второй\s+половине\s+дня)\b", cleaned, maxsplit=1, flags=re.IGNORECASE)[0].strip(" ,.?" )
    return re.split(r"\s+\b(?:телефон|номер|связаться|перезвонить|срочно|специалист)\b", cleaned, maxsplit=1, flags=re.IGNORECASE)[0].strip(" ,.?" )


def looks_like_location_answer(text: str) -> bool:
    lower = text.lower()
    blocked = ["связ", "специалист", "утром", "вечером", "днем", "ночью", "телефон", "номер", "сделк", "сопровод", "покуп", "прод", "аренд", "ипотек", "документ", "доки", "провер"]
    if any(marker in lower for marker in blocked) or not is_specific_location(text):
        return False
    markers = ["город", "район", "улица", "проспект", "шоссе", "переулок", "жк", "квартира", "дом"]
    return any(marker in lower for marker in markers) or bool(re.search(r"\b[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+)?\b", text))


def value_for_requested_field(field: str, text: str, phone_location: str | None = None) -> str | None:
    lower = text.lower()
    if field == "request_summary": return text if len(text) >= 8 and is_real_estate_related(text) else None
    if field == "deal_type":
        from app.extractors.deal import extract_deal_type
        return extract_deal_type(lower)
    if field == "property_location":
        return extract_location(text, allow_bare=True) or (text if len(text) >= 4 and looks_like_location_answer(text) else None)
    if field == "urgency":
        from app.extractors.urgency import extract_urgency
        return extract_urgency(lower)
    if field == "phone": return extract_phone(text, phone_location)
    if field == "preferred_contact_time":
        from app.extractors.time import extract_contact_time
        return extract_contact_time(lower)
    if field == "client_name":
        from app.extractors.name import extract_name
        return extract_name(text, allow_bare_lowercase=True, allow_preference_phrases=True)
    return None


__all__ = ["extract_bare_location", "extract_location", "is_specific_location", "looks_like_location_answer", "value_for_requested_field"]

__all__ = [
    "extract_bare_location",
    "extract_location",
    "is_specific_location",
    "looks_like_location_answer",
    "value_for_requested_field",
]
