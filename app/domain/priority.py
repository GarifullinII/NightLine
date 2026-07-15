from __future__ import annotations

import re
from typing import Any


VALID_PRIORITIES = {"normal", "high", "urgent"}
VALID_CATEGORIES = {"purchase", "sale", "rent", "mortgage", "legal_check", "deal_support"}

NON_URGENT_PATTERNS = [
    r"\bне\s+(?:очень\s+|особо\s+|так\s+)?срочн",
    r"\bнесрочн",
    r"\bнет\s+срочн",
    r"\bсрочн\w*\s+нет\b",
    r"\bбез\s+срочн",
    r"\bне\s+горит\b",
    r"\bбез\s+спешки\b",
    r"\bне\s+к\s+спеху\b",
    r"\bможно\s+планово\b",
    r"\bв\s+рабочее\s+время\b",
    r"\bкогда\s+будет\s+удобно\b",
]


def is_non_urgent_text(lower: str) -> bool:
    return any(re.search(pattern, lower) for pattern in NON_URGENT_PATTERNS)


def categorize(fields: dict[str, Any]) -> str:
    deal_type = str(fields.get("deal_type") or "").lower()
    if "покуп" in deal_type:
        return "purchase"
    if "прод" in deal_type:
        return "sale"
    if "аренд" in deal_type:
        return "rent"
    if "ипот" in deal_type:
        return "mortgage"
    if "провер" in deal_type or "документ" in deal_type:
        return "legal_check"
    return "deal_support"


def prioritize(fields: dict[str, Any]) -> str:
    joined = " ".join(str(value).lower() for value in fields.values() if value)
    if is_non_urgent_text(joined):
        joined = re.sub(r"\bсрочн\w*\b", "", joined)
        joined = re.sub(r"\bгорит\b", "", joined)
    if any(word in joined for word in ["срочн", "сегодня", "ночью", "горит", "прямо сейчас"]):
        return "urgent"
    if any(word in joined for word in ["завтра", "утром", "аванс", "задаток", "до указанного времени", "чем раньше"]):
        return "high"
    return "normal"


def routing_sla(priority: str) -> str:
    if priority == "urgent":
        return "urgent_callback"
    if priority == "high":
        return "early_morning_callback"
    return "next_business_morning"


def format_priority(priority: str) -> str:
    return {"urgent": "Срочный", "high": "Высокий", "normal": "Обычный"}.get(priority, "Обычный")
