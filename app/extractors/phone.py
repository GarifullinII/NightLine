from __future__ import annotations

import re

CITY_PHONE_CODES = {
    "москва": ("495", "499"), "санкт-петербург": ("812",), "петербург": ("812",), "спб": ("812",),
    "самара": ("846",), "тольятти": ("8482",), "казань": ("843",), "нижний новгород": ("831",),
    "екатеринбург": ("343",), "новосибирск": ("383",), "краснодар": ("861",), "сочи": ("862",),
    "ростов-на-дону": ("863",), "уфа": ("347",), "пермь": ("342",), "саратов": ("8452",),
    "волгоград": ("8442",), "воронеж": ("473",), "красноярск": ("391",), "омск": ("3812",),
    "челябинск": ("351",), "тюмень": ("3452",), "сызрань": ("8464",),
}


def extract_phone(text: str, location: str | None = None) -> str | None:
    return normalize_russian_phone(text, location)


def normalize_russian_phone(text: str, location: str | None = None) -> str | None:
    digits = re.sub(r"\D", "", text)
    stripped = text.strip()
    location_codes = phone_codes_for_location(location)
    if len(digits) == 11:
        if stripped.startswith("+7") and digits.startswith("7"):
            national = digits[1:]
        elif stripped.startswith("8") and digits.startswith("8"):
            national = digits[1:]
        else:
            return None
        if national.startswith("9"):
            return "+7" + national
        return normalize_landline_national_number(national, location_codes)
    if len(digits) == 10:
        return normalize_landline_national_number(digits, location_codes)
    if 5 <= len(digits) <= 7:
        return normalize_local_landline_number(digits, location_codes)
    return None


def normalize_landline_national_number(national: str, location_codes: tuple[str, ...]) -> str | None:
    if national.startswith("9") or national.startswith("800"):
        return None
    known_codes = matching_city_phone_codes(national)
    if not known_codes or (location_codes and not any(national.startswith(code) for code in location_codes)):
        return None
    return "+7" + national


def normalize_local_landline_number(local_number: str, location_codes: tuple[str, ...]) -> str | None:
    if not location_codes:
        return None
    possible_codes = [code for code in location_codes if len(local_number) == 10 - len(code)]
    if len(possible_codes) != 1:
        return None
    return "+7" + possible_codes[0] + local_number


def phone_codes_for_location(location: str | None) -> tuple[str, ...]:
    if not location:
        return ()
    normalized = location.lower().replace("ё", "е")
    codes: list[str] = []
    for city, city_codes in CITY_PHONE_CODES.items():
        if city.replace("ё", "е") in normalized:
            codes.extend(city_codes)
    return tuple(dict.fromkeys(codes))


def matching_city_phone_codes(national: str) -> tuple[str, ...]:
    return tuple(code for code in all_city_phone_codes() if national.startswith(code))


def all_city_phone_codes() -> tuple[str, ...]:
    codes = {code for city_codes in CITY_PHONE_CODES.values() for code in city_codes}
    return tuple(sorted(codes, key=len, reverse=True))


def looks_like_phone_answer(text: str) -> bool:
    return len(re.sub(r"\D", "", text)) > 0


__all__ = ["extract_phone", "looks_like_phone_answer", "normalize_landline_national_number", "normalize_local_landline_number", "normalize_russian_phone"]

__all__ = [
    "extract_phone",
    "looks_like_phone_answer",
    "normalize_landline_national_number",
    "normalize_local_landline_number",
    "normalize_russian_phone",
]
