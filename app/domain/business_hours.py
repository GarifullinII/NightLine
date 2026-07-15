from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class BusinessHoursStatus:
    is_open: bool
    reason: str
    local_time: datetime
    timezone: str
    open_time: str
    close_time: str
    working_days: tuple[int, ...]
    holidays: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "is_open": self.is_open,
            "reason": self.reason,
            "local_time": self.local_time.isoformat(),
            "timezone": self.timezone,
            "open_time": self.open_time,
            "close_time": self.close_time,
            "working_days": list(self.working_days),
            "holidays": list(self.holidays),
        }


@dataclass(frozen=True)
class BusinessHours:
    timezone: str = "Europe/Moscow"
    open_time: str = "09:00"
    close_time: str = "20:00"
    working_days: str = "1,2,3,4,5,6,7"
    holidays: str = ""

    def status(self, now: datetime | None = None) -> BusinessHoursStatus:
        zone = parse_timezone(self.timezone)
        local_now = datetime.now(zone) if now is None else to_local_time(now, zone)
        open_time = parse_time(self.open_time)
        close_time = parse_time(self.close_time)
        working_days = parse_working_days(self.working_days)
        holidays = parse_holidays(self.holidays)

        reason = "open"
        is_open = True
        if local_now.date() in holidays:
            is_open = False
            reason = "holiday"
        elif local_now.isoweekday() not in working_days:
            is_open = False
            reason = "closed_day"
        elif not is_time_inside_window(local_now.time(), open_time, close_time):
            is_open = False
            reason = "outside_hours"

        return BusinessHoursStatus(
            is_open=is_open,
            reason=reason,
            local_time=local_now,
            timezone=self.timezone,
            open_time=format_time(open_time),
            close_time=format_time(close_time),
            working_days=working_days,
            holidays=tuple(day.isoformat() for day in sorted(holidays)),
        )


def parse_timezone(value: str) -> ZoneInfo:
    try:
        return ZoneInfo(value)
    except ZoneInfoNotFoundError as error:
        raise ValueError(f"Unknown timezone: {value}") from error


def to_local_time(value: datetime, zone: ZoneInfo) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=zone)
    return value.astimezone(zone)


def parse_time(value: str) -> time:
    try:
        return time.fromisoformat(value.strip())
    except ValueError as error:
        raise ValueError(f"Invalid business time: {value}") from error


def parse_working_days(value: str) -> tuple[int, ...]:
    days: list[int] = []
    for item in split_csv(value):
        day = int(item)
        if not 1 <= day <= 7:
            raise ValueError(f"Business working day must be from 1 to 7: {item}")
        days.append(day)
    return tuple(dict.fromkeys(days)) or (1, 2, 3, 4, 5, 6, 7)


def parse_holidays(value: str) -> set[date]:
    return {date.fromisoformat(item) for item in split_csv(value)}


def split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def is_time_inside_window(current: time, open_time: time, close_time: time) -> bool:
    if open_time == close_time:
        return True
    if open_time < close_time:
        return open_time <= current < close_time
    return current >= open_time or current < close_time


def format_time(value: time) -> str:
    return value.strftime("%H:%M")
