from __future__ import annotations

import re
from typing import Any

from app.domain.priority import is_non_urgent_text
from app.extractors.time import extract_contact_time


def is_non_urgent(lower: str) -> bool:
    return is_non_urgent_text(lower)


def extract_urgency(lower: str) -> str | None:
    if is_non_urgent(lower):
        return "планово, в рабочее время"
    if any(word in lower for word in ["срочн", "сегодня", "ночью", "горит", "прямо сейчас"]) or re.search(r"\bсейчас\b", lower):
        return "срочная: нужен контакт как можно скорее"
    if any(phrase in lower for phrase in ["чем раньше тем лучше", "чем раньше, тем лучше", "как можно раньше", "как можно скорее", "побыстрее", "быстрее"]):
        return "высокая: чем раньше, тем лучше"
    if any(word in lower for word in ["ранним утром", "рано утром", "с утра"]):
        return "высокая: нужен контакт ранним утром"
    contact_time = extract_contact_time(lower)
    if re.search(r"\bдо\s+(девяти|десяти|одиннадцати)\b", lower) or (contact_time and contact_time.startswith("до ")):
        return "высокая: нужен контакт до указанного времени"
    if "утром" in lower:
        return "высокая: нужен контакт утром"
    if "завтра" in lower:
        return "высокая: нужен контакт завтра"
    if any(phrase in lower for phrase in ["до обеда", "в первой половине дня", "первая половина дня", "ближе к обеду", "в обед"]):
        return "планово: связь в первой половине дня"
    if any(phrase in lower for phrase in ["во второй половине дня", "вторая половина дня", "после обеда"]):
        return "планово: связь во второй половине дня"
    if any(phrase in lower for phrase in ["ближе к вечеру", "к вечеру", "вечером", "после работы"]):
        return "планово: связь ближе к вечеру"
    if contact_time:
        return "планово: связь к указанному времени"
    if "днем" in lower or "днём" in lower:
        return "планово: связь днем"
    if any(word in lower for word in ["неделя", "рабочий день"]):
        return "планово, в рабочее время"
    return None


def should_replace_urgency(current: Any, candidate: str) -> bool:
    return not current or urgency_score(candidate) > urgency_score(str(current))


def urgency_score(value: str) -> int:
    lower = value.lower()
    if "сроч" in lower: return 400
    if "чем раньше" in lower: return 320
    if "до указанного времени" in lower: return 310
    if "ранним утром" in lower: return 300
    if "утром" in lower: return 290
    if "завтра" in lower: return 280
    if "высок" in lower: return 270
    if "план" in lower or "рабочее время" in lower: return 100
    return 0


__all__ = ["extract_urgency", "is_non_urgent", "should_replace_urgency", "urgency_score"]
