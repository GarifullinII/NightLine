from __future__ import annotations

import re


def extract_contact_time(lower: str) -> str | None:
    patterns = [
        r"прямо сейчас", r"как можно скорее", r"сейчас",
        r"ранним утром", r"рано утром", r"завтра утром", r"до обеда", r"в первой половине дня",
        r"первая половина дня", r"ближе к обеду", r"в обед", r"во второй половине дня",
        r"вторая половина дня", r"после обеда", r"ближе к вечеру", r"к вечеру", r"после работы",
        r"с\s+\d{1,2}(?::\d{2})?\s+до\s+\d{1,2}(?::\d{2})?",
        r"\d{1,2}(?::\d{2})?\s*[-–]\s*\d{1,2}(?::\d{2})?",
        r"(?:ближе к|около|примерно в|в|к)\s+\d{1,2}(?::\d{2})?",
        r"до\s+(?:\d{1,2}(?::\d{2})?|девяти|десяти|одиннадцати)",
        r"(?:после|с)\s+\d{1,2}(?::\d{2})?",
        r"утром", r"днем", r"вечером", r"в любое время",
    ]
    for pattern in patterns:
        match = re.search(pattern, lower)
        if match:
            normalized = normalize_contact_time(match.group(0))
            if normalized:
                return normalized
    return None


def normalize_contact_time(value: str) -> str | None:
    if not has_valid_time_values(value):
        return None
    return re.sub(r"\b(\d{1,2})(?::(\d{2}))?\b", lambda match: format_time_token(match.group(1), match.group(2)), value)


def format_time_token(hour_text: str, minute_text: str | None) -> str:
    return f"{int(hour_text):02d}:{int(minute_text or '0'):02d}"


def has_valid_time_values(value: str) -> bool:
    for hour_text, minute_text in re.findall(r"\b(\d{1,2})(?::(\d{2}))?\b", value):
        if not 0 <= int(hour_text) <= 23 or not 0 <= int(minute_text or "0") <= 59:
            return False
    return True


__all__ = ["extract_contact_time", "normalize_contact_time"]

__all__ = ["extract_contact_time", "normalize_contact_time"]
