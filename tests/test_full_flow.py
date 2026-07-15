from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.adapters.jsonl_storage import RequestStorage
from app.application.manager import DialogManager
from app.domain.business_hours import BusinessHoursStatus


class LocalLLM:
    provider = "local"

    def is_configured(self) -> bool:
        return False

    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, object] | None:
        return None


class ClosedHours:
    def status(self, now: datetime | None = None) -> BusinessHoursStatus:
        return BusinessHoursStatus(
            is_open=False,
            reason="outside_hours",
            local_time=now or datetime(2026, 7, 15, 21, 0, tzinfo=timezone.utc),
            timezone="Europe/Moscow",
            open_time="09:00",
            close_time="20:00",
            working_days=(1, 2, 3, 4, 5, 6, 7),
            holidays=(),
        )


class FullFlowTest(unittest.TestCase):
    def test_full_dialog_flow_persists_and_classifies_request(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            storage = RequestStorage(Path(tmp_dir))
            manager = DialogManager(storage=storage, llm=LocalLLM(), business_hours=ClosedHours())
            session_id, greeting, _ = manager.start_session()
            self.assertIn("нерабочее время", greeting)

            messages = [
                "Хотим купить квартиру в Самаре, нужно срочно разобраться с авансом.",
                "Утром",
                "Иван",
                "8 900 123 45 67",
            ]
            completed = False
            record = None
            for message in messages:
                returned_id, reply, completed, state, record = asyncio.run(manager.handle_message(session_id, message, "text"))
                self.assertEqual(returned_id, session_id)
                self.assertTrue(reply)
            self.assertTrue(completed)
            assert record is not None
            self.assertEqual(record["category"], "purchase")
            self.assertEqual(record["priority"], "urgent")
            self.assertEqual(record["status"], "new_after_hours")
            self.assertEqual(record["fields"]["property_location"], "в Самаре")
            self.assertEqual(record["fields"]["phone"], "+79001234567")
            self.assertEqual(storage.list_recent(1)[0]["id"], record["id"])


if __name__ == "__main__":
    unittest.main()
