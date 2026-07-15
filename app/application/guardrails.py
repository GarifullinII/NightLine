from __future__ import annotations

from app.application.session import DialogSession
from app.extractors.common import is_real_estate_related
from app.extractors.location import value_for_requested_field


def is_off_topic_message(session: DialogSession, text: str) -> bool:
    if is_real_estate_related(text):
        return False
    requested_field = session.last_question_field
    if requested_field and requested_field != "request_summary":
        location = str(session.fields.get("property_location") or "")
        if value_for_requested_field(requested_field, text, location):
            return False
    return True


def remember_off_topic(session: DialogSession, text: str) -> None:
    if text not in session.off_topic_messages:
        session.off_topic_messages.append(text)


def is_client_question(text: str) -> bool:
    lower = text.lower().strip()
    lower = lower.replace("где-то", "").replace("где то", "")
    return any(marker in lower for marker in ["?", "какие", "какой", "какая", "какую", "где", "сколько", "можно ли"])


def remember_client_question(session: DialogSession, text: str) -> None:
    questions = list(session.fields.get("client_questions") or [])
    if text not in questions:
        questions.append(text)
    session.fields["client_questions"] = questions
    session.last_note = "Дополнительно зафиксировал вопрос клиента."
