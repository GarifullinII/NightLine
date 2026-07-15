from __future__ import annotations

import asyncio
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.application.dialog import (
    REQUIRED_FIELDS,
    DialogManager,
    DialogSession,
)
from app.domain.priority import prioritize
from app.domain.business_hours import BusinessHoursStatus
from app.extractors.location import extract_location, value_for_requested_field
from app.extractors.urgency import extract_urgency, should_replace_urgency
from app.adapters.jsonl_storage import RequestStorage


class DummyLLM:
    provider = "local"

    def is_configured(self) -> bool:
        return False

    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, object] | None:
        return None


class FixedBusinessHours:
    def __init__(self, is_open: bool) -> None:
        self.is_open = is_open

    def status(self, now: datetime | None = None) -> BusinessHoursStatus:
        return BusinessHoursStatus(
            is_open=self.is_open,
            reason="open" if self.is_open else "outside_hours",
            local_time=now or datetime(2026, 7, 14, 21, 0, tzinfo=timezone.utc),
            timezone="Europe/Moscow",
            open_time="09:00",
            close_time="20:00",
            working_days=(1, 2, 3, 4, 5, 6, 7),
            holidays=(),
        )


class MemoryStorage:
    def __init__(self) -> None:
        self.sessions: dict[str, dict[str, object]] = {}
        self.records: list[dict[str, object]] = []
        self.events: list[str] = []

    def save_session(self, session_id: str, session_data: dict[str, object], locked: bool = True) -> None:
        self.sessions[session_id] = session_data

    def load_session(self, session_id: str, locked: bool = True) -> dict[str, object] | None:
        return self.sessions.get(session_id)

    def session_lock(self, session_id: str):
        return nullcontext()

    def append(self, record: dict[str, object]) -> None:
        self.events.append("append")
        self.records.append(record)


class RecordingIntegration:
    def __init__(self, storage: MemoryStorage) -> None:
        self.storage = storage

    async def deliver_request(self, record: dict[str, object]) -> dict[str, object]:
        self.storage.events.append("deliver")
        return {"status": "delivered", "queued": False}


class DialogExtractionTest(unittest.TestCase):
    def test_uncertain_answer_is_not_accepted_as_location(self) -> None:
        self.assertIsNone(extract_location("не знаю", allow_bare=True))
        self.assertIsNone(value_for_requested_field("property_location", "не знаю"))

    def test_higher_urgency_is_not_replaced_by_weaker_high_urgency(self) -> None:
        current = extract_urgency("чем раньше, тем лучше")
        candidate = extract_urgency("можно завтра")

        self.assertEqual(current, "высокая: чем раньше, тем лучше")
        self.assertEqual(candidate, "высокая: нужен контакт завтра")
        self.assertFalse(should_replace_urgency(current, candidate))
        self.assertTrue(should_replace_urgency(candidate, current))

    def test_non_urgent_phrases_are_not_treated_as_urgent(self) -> None:
        self.assertEqual(extract_urgency("не срочно"), "планово, в рабочее время")
        self.assertEqual(extract_urgency("да нет срочности нет"), "планово, в рабочее время")
        self.assertEqual(extract_urgency("без срочности"), "планово, в рабочее время")
        self.assertEqual(extract_urgency("не горит, можно в рабочее время"), "планово, в рабочее время")
        self.assertEqual(prioritize({"urgency": "планово, в рабочее время", "request_summary": "не срочно"}), "normal")
        self.assertEqual(prioritize({"urgency": "да нет срочности нет"}), "normal")

    def test_current_contact_request_answers_urgency_question(self) -> None:
        storage = MemoryStorage()
        manager = DialogManager(storage=storage, llm=DummyLLM())
        session = DialogSession(
            id="session-urgency",
            created_at=datetime.now(timezone.utc),
            last_activity_at=datetime.now(timezone.utc),
            fields={key: None for key in REQUIRED_FIELDS},
            last_question_field="urgency",
        )
        session.fields["request_summary"] = "Хочу купить квартиру в Самаре"
        session.fields["deal_type"] = "покупка"
        session.fields["property_location"] = "в Самаре"
        manager.sessions[session.id] = session
        storage.save_session(session.id, session.to_dict())

        _, reply, completed, state, record = asyncio.run(
            manager.handle_message(session.id, "Я бы хотел связаться сейчас", "text")
        )

        self.assertFalse(completed)
        self.assertIsNone(record)
        self.assertEqual(state["fields"]["urgency"], "срочная: нужен контакт как можно скорее")
        self.assertEqual(state["fields"]["preferred_contact_time"], "сейчас")
        self.assertEqual(state["off_topic_count"], 0)
        self.assertIn("срочность", reply)

    def test_current_contact_request_is_captured_before_real_estate_topic(self) -> None:
        storage = MemoryStorage()
        manager = DialogManager(storage=storage, llm=DummyLLM())
        session_id, _, _ = manager.start_session()

        _, reply, completed, state, record = asyncio.run(
            manager.handle_message(session_id, "Я бы хотел связаться сейчас", "text")
        )

        self.assertFalse(completed)
        self.assertIsNone(record)
        self.assertEqual(state["fields"]["urgency"], "срочная: нужен контакт как можно скорее")
        self.assertEqual(state["fields"]["preferred_contact_time"], "сейчас")
        self.assertEqual(state["off_topic_count"], 0)
        self.assertEqual(state["last_question_field"], "request_summary")
        self.assertIn("Зафиксировал: срочность", reply)
        self.assertIn("по какому вопросу", reply)

    def test_non_name_phrase_does_not_capture_name_before_topic(self) -> None:
        storage = MemoryStorage()
        manager = DialogManager(storage=storage, llm=DummyLLM())
        session_id, _, _ = manager.start_session()

        _, reply, completed, state, record = asyncio.run(
            manager.handle_message(session_id, "Как можно страшнее", "text")
        )

        self.assertFalse(completed)
        self.assertIsNone(record)
        self.assertIsNone(state["fields"]["client_name"])
        self.assertEqual(state["last_question_field"], "request_summary")
        self.assertNotIn("зафиксировал имя", reply.lower())
        self.assertIn("по какому вопросу", reply)

    def test_name_phrase_is_captured_before_topic(self) -> None:
        storage = MemoryStorage()
        manager = DialogManager(storage=storage, llm=DummyLLM())
        session_id, _, _ = manager.start_session()

        _, reply, completed, state, record = asyncio.run(
            manager.handle_message(session_id, "Зови меня Николай", "text")
        )

        self.assertFalse(completed)
        self.assertIsNone(record)
        self.assertEqual(state["fields"]["client_name"], "Николай")
        self.assertEqual(state["last_question_field"], "request_summary")
        self.assertIn("Николай, зафиксировал имя", reply)
        self.assertIn("по какому вопросу", reply)

    def test_dialog_reasks_for_location_on_uncertain_answer(self) -> None:
        storage = MemoryStorage()
        manager = DialogManager(storage=storage, llm=DummyLLM())
        session = DialogSession(
            id="session-1",
            created_at=datetime.now(timezone.utc),
            last_activity_at=datetime.now(timezone.utc),
            fields={key: None for key in REQUIRED_FIELDS},
            last_question_field="property_location",
        )
        session.fields["request_summary"] = "Нужна помощь с покупкой квартиры"
        session.fields["deal_type"] = "покупка"
        manager.sessions[session.id] = session
        storage.save_session(session.id, session.to_dict())

        _, reply, completed, state, record = asyncio.run(
            manager.handle_message(session.id, "не знаю", "text")
        )

        self.assertFalse(completed)
        self.assertIsNone(record)
        self.assertIsNone(state["fields"]["property_location"])
        self.assertEqual(state["last_question_field"], "property_location")
        self.assertEqual(state["off_topic_count"], 0)
        self.assertIn("город, район, ЖК или адрес", reply)

    def test_dialog_accepts_approximate_location_near_city(self) -> None:
        storage = MemoryStorage()
        manager = DialogManager(storage=storage, llm=DummyLLM())
        session = DialogSession(
            id="session-location",
            created_at=datetime.now(timezone.utc),
            last_activity_at=datetime.now(timezone.utc),
            fields={key: None for key in REQUIRED_FIELDS},
            last_question_field="property_location",
        )
        session.fields["request_summary"] = "Хочу купить квартиру"
        session.fields["deal_type"] = "покупка"
        session.fields["urgency"] = "планово, в рабочее время"
        session.fields["preferred_contact_time"] = "в рабочее время"
        manager.sessions[session.id] = session
        storage.save_session(session.id, session.to_dict())

        _, reply, completed, state, record = asyncio.run(
            manager.handle_message(session.id, "где-то под самарой", "text")
        )

        self.assertFalse(completed)
        self.assertIsNone(record)
        self.assertEqual(state["fields"]["property_location"], "под самарой")
        self.assertNotIn("client_questions", state["fields"])
        self.assertEqual(state["off_topic_count"], 0)
        self.assertEqual(state["last_question_field"], "client_name")
        self.assertIn("Как к вам обращаться", reply)

    def test_start_session_uses_business_hours_in_greeting(self) -> None:
        open_manager = DialogManager(
            storage=MemoryStorage(),
            llm=DummyLLM(),
            business_hours=FixedBusinessHours(is_open=True),
        )
        closed_manager = DialogManager(
            storage=MemoryStorage(),
            llm=DummyLLM(),
            business_hours=FixedBusinessHours(is_open=False),
        )

        _, open_reply, open_state = open_manager.start_session()
        _, closed_reply, closed_state = closed_manager.start_session()

        self.assertIn("Сейчас рабочее время", open_reply)
        self.assertTrue(open_state["business_hours"]["is_open"])
        self.assertIn("Сейчас нерабочее время", closed_reply)
        self.assertFalse(closed_state["business_hours"]["is_open"])

    def test_request_is_saved_before_crm_delivery(self) -> None:
        storage = MemoryStorage()
        manager = DialogManager(
            storage=storage,
            llm=DummyLLM(),
            integration=RecordingIntegration(storage),
            business_hours=FixedBusinessHours(is_open=False),
        )
        session = DialogSession(
            id="session-2",
            created_at=datetime.now(timezone.utc),
            last_activity_at=datetime.now(timezone.utc),
            fields={
                "request_summary": "Нужна помощь с покупкой квартиры",
                "deal_type": "покупка",
                "property_location": "Нижний Новгород",
                "urgency": "утром",
                "client_name": "Иван",
                "phone": "+79001234567",
                "preferred_contact_time": "утром",
            },
            last_question_field="phone",
            business_hours_status=FixedBusinessHours(is_open=False).status(),
        )
        manager.sessions[session.id] = session
        storage.save_session(session.id, session.to_dict())

        _, _, completed, _, record = asyncio.run(
            manager.handle_message(session.id, "8 999 171 99 18", "text")
        )

        self.assertTrue(completed)
        self.assertIsNotNone(record)
        self.assertEqual(storage.events[:2], ["append", "deliver"])

    def test_session_is_restored_from_storage_after_manager_restart(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            storage = RequestStorage(Path(tmp_dir))
            first_manager = DialogManager(
                storage=storage,
                llm=DummyLLM(),
                business_hours=FixedBusinessHours(is_open=False),
            )
            session_id, _, _ = first_manager.start_session()
            second_manager = DialogManager(
                storage=storage,
                llm=DummyLLM(),
                business_hours=FixedBusinessHours(is_open=False),
            )

            returned_session_id, _, completed, state, _ = asyncio.run(
                second_manager.handle_message(session_id, "Хочу купить квартиру в Нижнем Новгороде", "text")
            )

            self.assertEqual(returned_session_id, session_id)
            self.assertFalse(completed)
            self.assertEqual(state["fields"]["deal_type"], "покупка")


if __name__ == "__main__":
    unittest.main()
