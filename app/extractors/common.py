from __future__ import annotations

import re

from app.domain.constants import UNCERTAIN_LOCATION_ANSWERS


def is_uncertain_location_answer(lower: str) -> bool:
    normalized = lower.strip(" .,!?:;")
    return normalized in UNCERTAIN_LOCATION_ANSWERS or any(
        normalized.startswith(f"{answer} ") for answer in UNCERTAIN_LOCATION_ANSWERS
    )


def is_specific_location(text: str) -> bool:
    normalized = text.strip(" .,!?:;").lower()
    if is_uncertain_location_answer(normalized):
        return False
    if normalized in {"город", "в город", "район", "в район", "адрес", "по адресу", "объект", "квартира", "дом"}:
        return False
    words = [word for word in re.split(r"\s+", normalized) if word]
    return len(words) >= 2 or normalized not in {"город", "район", "адрес", "объект"}


def is_real_estate_related(text: str) -> bool:
    lower = text.lower()
    markers = [
        "недвиж", "квартир", "дом", "объект", "сделк", "покуп", "купить", "прод", "аренд", "ипотек",
        "документ", "провер", "аванс", "задат", "риелтор", "риэлтор", "юрист", "собственник", "договор",
        "росреестр", "егрн", "регистрац", "район", "город", "адрес", "жк", "новострой", "вторич",
        "участок", "коммерческ", "показ",
    ]
    return any(marker in lower for marker in markers)

