from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo
import unittest

from app.domain.business_hours import BusinessHours


class BusinessHoursTest(unittest.TestCase):
    def test_open_inside_configured_window(self) -> None:
        schedule = BusinessHours(
            timezone="Europe/Moscow",
            open_time="09:00",
            close_time="20:00",
            working_days="1,2,3,4,5,6,7",
        )

        status = schedule.status(datetime(2026, 7, 14, 10, 0, tzinfo=ZoneInfo("Europe/Moscow")))

        self.assertTrue(status.is_open)
        self.assertEqual(status.reason, "open")
        self.assertEqual(status.timezone, "Europe/Moscow")

    def test_closed_outside_window_and_on_holiday(self) -> None:
        schedule = BusinessHours(
            timezone="Europe/Moscow",
            open_time="09:00",
            close_time="20:00",
            working_days="1,2,3,4,5,6,7",
            holidays="2026-07-14",
        )

        holiday_status = schedule.status(datetime(2026, 7, 14, 10, 0, tzinfo=ZoneInfo("Europe/Moscow")))
        evening_status = schedule.status(datetime(2026, 7, 15, 20, 0, tzinfo=ZoneInfo("Europe/Moscow")))

        self.assertFalse(holiday_status.is_open)
        self.assertEqual(holiday_status.reason, "holiday")
        self.assertFalse(evening_status.is_open)
        self.assertEqual(evening_status.reason, "outside_hours")

    def test_closed_on_non_working_day(self) -> None:
        schedule = BusinessHours(
            timezone="Europe/Moscow",
            open_time="09:00",
            close_time="20:00",
            working_days="1,2,3,4,5",
        )

        status = schedule.status(datetime(2026, 7, 18, 10, 0, tzinfo=ZoneInfo("Europe/Moscow")))

        self.assertFalse(status.is_open)
        self.assertEqual(status.reason, "closed_day")


if __name__ == "__main__":
    unittest.main()
