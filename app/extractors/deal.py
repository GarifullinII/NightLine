from __future__ import annotations

from app.extractors.common import is_real_estate_related


def extract_deal_type(lower: str) -> str | None:
    mapping = {
        "покуп": "покупка",
        "купить": "покупка",
        "прод": "продажа",
        "аренд": "аренда",
        "ипот": "ипотека",
        "документ": "проверка документов",
        "доки": "проверка документов",
        "доков": "проверка документов",
        "док": "проверка документов",
        "проверить док": "проверка документов",
        "проверка док": "проверка документов",
        "провер": "проверка объекта",
        "сопровожд": "сопровождение сделки",
        "сопровод": "сопровождение сделки",
        "сопровести": "сопровождение сделки",
        "задат": "сопровождение сделки",
        "аванс": "сопровождение сделки",
    }
    for marker, value in mapping.items():
        if marker in lower:
            return value
    return None


__all__ = ["extract_deal_type", "is_real_estate_related"]

__all__ = ["extract_deal_type", "is_real_estate_related"]
