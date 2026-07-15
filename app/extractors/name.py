from __future__ import annotations

import re

NAME_STOPWORDS = {
    "хочу", "надо", "нужно", "можно", "купить", "продать", "снять", "арендовать", "квартира", "квартиру",
    "дом", "сделка", "сделку", "документы", "телефон", "номер", "срочно", "сегодня", "завтра", "утром",
    "вечером", "днем", "днём", "день", "вечер", "обед", "просто", "не", "нет", "да", "ага", "угу", "ок",
    "окей", "хорошо", "ладно", "знаю", "позже", "раньше", "быстрее", "хотел", "хотела", "хотелось",
    "связаться", "перезвонить", "бы",
}


def extract_name(text: str, allow_bare_lowercase: bool = True, allow_preference_phrases: bool = False) -> str | None:
    cleaned = text.strip(" .,!?:;")
    patterns = [
        r"(?:\bменя\s+зовут\b|\bэто\b)\s+([А-ЯЁA-Z][а-яёa-z-]{1,30})",
        r"\bя\s+([А-ЯЁA-Z][а-яёa-z-]{1,30})(?:\s*$|[,.!?;:])",
        r"(?:зови(?:те)? меня|назови(?:те)? меня)\s+просто\s+([А-ЯЁA-Z][а-яёa-z-]{1,30})",
        r"(?:зови(?:те)? меня|зови(?:те)?|назови(?:те)? меня|запишите)(?:,?\s+пожалуйста,?)?\s+([А-ЯЁA-Z][а-яёa-z-]{1,30})",
        r"(?:обращайтесь ко мне как|обращайся ко мне как|ко мне обращайтесь как|ко мне обращайся как)\s+([А-ЯЁA-Z][а-яёa-z-]{1,30})",
        r"(?:обращайтесь ко мне|обращайся ко мне|ко мне обращайтесь|ко мне обращайся)\s+([А-ЯЁA-Z][а-яёa-z-]{1,30})",
    ]
    if allow_preference_phrases:
        patterns.append(r"(?:можно|лучше|давайте)\s+(?:просто\s+)?([А-ЯЁA-Z][а-яёa-z-]{1,30})")
    for pattern in patterns:
        match = re.search(pattern, cleaned, flags=re.IGNORECASE)
        if match:
            return normalize_name(match.group(1))
    bare_name = re.fullmatch(r"([А-ЯЁA-Z][а-яёa-z-]{1,30})", cleaned)
    if bare_name and (allow_bare_lowercase or cleaned[:1].isupper()):
        return normalize_name(bare_name.group(1))
    return None


def normalize_name(value: str) -> str | None:
    name = value.strip(" .,!?:;")
    if not name or name.lower() in NAME_STOPWORDS:
        return None
    return name[:1].upper() + name[1:].lower()

__all__ = ["extract_name", "normalize_name"]
