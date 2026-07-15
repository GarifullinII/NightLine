from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from app.application.guardrails import is_client_question, is_off_topic_message, remember_client_question, remember_off_topic
from app.application.privacy import fields_for_llm, format_confirmation_value, normalize_text, redact_pii_text
from app.application.prompts import QUESTION_BY_FIELD
from app.application.session import DialogSession
from app.domain.business_hours import BusinessHours, BusinessHoursStatus
from app.domain.constants import CONFIRMATION_LABELS, REQUIRED_FIELDS
from app.domain.models import RequestRecord
from app.domain.priority import VALID_CATEGORIES, VALID_PRIORITIES, categorize, format_priority, prioritize
from app.domain.request_records import build_request_record
from app.extractors.common import is_real_estate_related, is_uncertain_location_answer
from app.extractors.deal import extract_deal_type
from app.extractors.location import extract_location, value_for_requested_field
from app.extractors.name import extract_name
from app.extractors.phone import extract_phone, looks_like_phone_answer
from app.extractors.time import extract_contact_time
from app.extractors.urgency import extract_urgency, should_replace_urgency
from app.extractors.llm_updates import normalize_llm_update_value
from app.ports.crm import CRMPort
from app.ports.llm import LLMPort
from app.ports.storage import StoragePort


class DialogManager:
    def __init__(self, storage: StoragePort, llm: LLMPort, integration: CRMPort | None = None, business_hours: BusinessHours | None = None, session_ttl_seconds: int = 7200, max_active_sessions: int = 500, allow_llm_pii: bool = False) -> None:
        self.storage = storage
        self.llm = llm
        self.integration = integration
        self.business_hours = business_hours or BusinessHours()
        self.sessions: dict[str, DialogSession] = {}
        self.session_ttl = timedelta(seconds=max(60, session_ttl_seconds))
        self.max_active_sessions = max(1, max_active_sessions)
        self.allow_llm_pii = allow_llm_pii

    def start_session(self) -> tuple[str, str, dict[str, Any]]:
        self._cleanup_sessions()
        session_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        business_status = self.business_hours.status(now)
        session = DialogSession(id=session_id, created_at=now, last_activity_at=now, fields={key: None for key in REQUIRED_FIELDS}, business_hours_status=business_status)
        greeting = self._greeting_for_business_status(business_status)
        session.messages.append({"role": "assistant", "content": greeting})
        session.last_question_field = "request_summary"
        self.sessions[session_id] = session
        self.storage.save_session(session_id, session.to_dict())
        self._enforce_session_limit()
        return session_id, greeting, self._public_state(session)

    def _greeting_for_business_status(self, status: BusinessHoursStatus) -> str:
        prefix = (
            "Добрый день. Сейчас рабочее время, я зафиксирую обращение и передам его специалисту по недвижимости."
            if status.is_open else
            "Добрый вечер. Сейчас нерабочее время, но я зафиксирую обращение и передам его специалисту по недвижимости."
        )
        return f"{prefix} Сообщите, пожалуйста, по какому вопросу вы обращаетесь?"

    async def handle_message(self, session_id: str, text: str, input_mode: str) -> tuple[str, str, bool, dict[str, Any], dict[str, Any] | None]:
        self._cleanup_sessions()
        with self.storage.session_lock(session_id):
            persisted = self.storage.load_session(session_id, locked=False)
            if persisted:
                session = DialogSession.from_dict(persisted)
                self.sessions[session_id] = session
            else:
                session = self.sessions.get(session_id)
            if session is None:
                new_id, greeting, state = self.start_session()
                return new_id, greeting, False, state, None
            async with session.lock:
                session.last_activity_at = datetime.now(timezone.utc)
                result = await self._handle_existing_message(session, text, input_mode)
                self.storage.save_session(session.id, session.to_dict(), locked=False)
                return result

    def _cleanup_sessions(self) -> None:
        now = datetime.now(timezone.utc)
        expired = [sid for sid, session in self.sessions.items() if not session.lock.locked() and now - (session.last_activity_at or session.created_at) > self.session_ttl]
        for sid in expired:
            self.sessions.pop(sid, None)
        self._enforce_session_limit()

    def _enforce_session_limit(self) -> None:
        overflow = len(self.sessions) - self.max_active_sessions
        if overflow <= 0:
            return
        removable = sorted((session for session in self.sessions.values() if not session.lock.locked()), key=lambda item: item.last_activity_at or item.created_at)
        for session in removable[:overflow]:
            self.sessions.pop(session.id, None)

    async def _handle_existing_message(self, session: DialogSession, text: str, input_mode: str) -> tuple[str, str, bool, dict[str, Any], dict[str, Any] | None]:
        if session.status == "completed":
            reply = "Заявка уже сохранена. Если нужно добавить деталь, начните новое обращение."
            session.messages.append({"role": "assistant", "content": reply})
            return session.id, reply, True, self._public_state(session), None

        clean_text = normalize_text(text)
        session.messages.append({"role": "user", "content": clean_text})
        intro_name = extract_name(clean_text, allow_bare_lowercase=False)
        if intro_name and not session.fields.get("client_name"):
            session.fields["client_name"] = intro_name
        phone_location = str(session.fields.get("property_location") or "")
        if session.last_question_field == "phone" and looks_like_phone_answer(clean_text) and not extract_phone(clean_text, phone_location):
            reply = "Номер телефона выглядит неполным или некорректным. Продиктуйте, пожалуйста, полный номер: мобильный на 8 или +7, либо городской стационарный номер с кодом города. Местный короткий номер можно принять, только если город уже указан."
            session.messages.append({"role": "assistant", "content": reply})
            return session.id, reply, False, self._public_state(session), None
        if session.last_question_field == "property_location" and is_uncertain_location_answer(clean_text.lower()):
            reply = "Понял. Чтобы передать заявку специалисту, нужен хотя бы город, район, ЖК или адрес объекта. Подскажите, пожалуйста, что известно по объекту?"
            session.messages.append({"role": "assistant", "content": reply})
            return session.id, reply, False, self._public_state(session), None
        if is_off_topic_message(session, clean_text):
            captured = self._capture_contact_timing(session, clean_text)
            prefix = f"Зафиксировал: {'; '.join(captured)}. " if captured else ""
            if intro_name:
                reply = f"{prefix}{intro_name}, зафиксировал имя. Сообщите, пожалуйста, по какому вопросу по недвижимости вы обращаетесь: покупка, продажа, аренда, ипотека, проверка документов или сопровождение сделки?"
            else:
                if not captured:
                    remember_off_topic(session, clean_text)
                reply = f"{prefix}Я могу зафиксировать только обращение по недвижимости: покупка, продажа, аренда, ипотека, проверка документов или сопровождение сделки. Сообщите, пожалуйста, по какому вопросу вы обращаетесь?"
            session.messages.append({"role": "assistant", "content": reply})
            return session.id, reply, False, self._public_state(session), None

        self._apply_local_extraction(session, clean_text)
        llm_updates = await self._extract_with_llm(session, clean_text)
        if llm_updates:
            self._merge_updates(session, llm_updates)
        missing = self._missing_fields(session)
        if missing:
            session.last_question_field = missing[0]
            reply = self._next_question(session, missing[0])
            session.messages.append({"role": "assistant", "content": reply})
            return session.id, reply, False, self._public_state(session), None

        record = await self._build_record(session, input_mode)
        record["integration_delivery"] = {"status": "pending_local", "target": "local_storage", "queued": True}
        self.storage.append(record)
        if self.integration:
            record["integration_delivery"] = await self.integration.deliver_request(record)
            record = RequestRecord.model_validate(record).model_dump(mode="json", exclude_none=True)
        session.status = "completed"
        session.saved_record_id = record["id"]
        reply = f"Спасибо, обращение зафиксировано. Приоритет заявки: {format_priority(record['priority']).lower()}. Я сохранил суть запроса, контакты и передам обращение специалисту."
        session.messages.append({"role": "assistant", "content": reply})
        return session.id, reply, True, self._public_state(session), record

    def _apply_local_extraction(self, session: DialogSession, text: str) -> None:
        lower = text.lower()
        session.last_note = None
        name = extract_name(text, allow_bare_lowercase=True, allow_preference_phrases=True) if session.last_question_field == "client_name" else None
        if name and not session.fields.get("client_name"):
            session.fields["client_name"] = name
        deal_type = extract_deal_type(lower)
        if deal_type:
            session.fields["deal_type"] = deal_type
        urgency = extract_urgency(lower)
        if urgency and should_replace_urgency(session.fields.get("urgency"), urgency):
            session.fields["urgency"] = urgency
        contact_time = extract_contact_time(lower)
        if contact_time:
            session.fields["preferred_contact_time"] = contact_time
        location = extract_location(text, allow_bare=session.last_question_field == "property_location")
        existing = str(session.fields.get("property_location") or "")
        if location and (not existing or (session.last_question_field == "property_location" and len(location) > len(existing))):
            session.fields["property_location"] = location
        phone_context = str(session.fields.get("property_location") or location or "")
        phone = extract_phone(text, phone_context)
        if phone:
            session.fields["phone"] = phone
        if len(text) > 25 and not session.fields.get("request_summary") and is_real_estate_related(text):
            session.fields["request_summary"] = text
        location_answer = session.last_question_field == "property_location" and extract_location(text, allow_bare=True)
        if is_client_question(text) and not location_answer:
            remember_client_question(session, text)
        if session.last_question_field and not session.fields.get(session.last_question_field):
            value = value_for_requested_field(session.last_question_field, text, phone_context)
            if value:
                session.fields[session.last_question_field] = value

    def _capture_contact_timing(self, session: DialogSession, text: str) -> list[str]:
        lower = text.lower()
        captured: list[str] = []
        urgency = extract_urgency(lower)
        if urgency and should_replace_urgency(session.fields.get("urgency"), urgency):
            session.fields["urgency"] = urgency
            captured.append(f"{CONFIRMATION_LABELS['urgency']} — {format_confirmation_value(urgency)}")
        contact_time = extract_contact_time(lower)
        if contact_time and not session.fields.get("preferred_contact_time"):
            session.fields["preferred_contact_time"] = contact_time
            captured.append(f"{CONFIRMATION_LABELS['preferred_contact_time']} — {format_confirmation_value(contact_time)}")
        return captured

    async def _extract_with_llm(self, session: DialogSession, text: str) -> dict[str, Any] | None:
        session.llm_error = None
        allowed = ["request_summary", "deal_type", "property_location", "urgency", "preferred_contact_time"]
        if self.allow_llm_pii:
            allowed.extend(["client_name", "phone"])
        try:
            result = await self.llm.complete_json(
                "Ты диспетчер голосового бота агентства недвижимости в нерабочее время. Извлекай только факты из сообщения клиента. Верни строгий JSON без Markdown.",
                f"Текущие поля заявки:\n{fields_for_llm(session.fields, self.allow_llm_pii)}\n\nПоследнее сообщение клиента:\n{ text if self.allow_llm_pii else redact_pii_text(text, session.fields)}\n\nВерни JSON с ключом updates. Внутри updates могут быть только поля: {', '.join(allowed)}. Если факта нет, не добавляй поле. Не выдумывай.",
            )
        except Exception as error:
            session.llm_error = f"LLM extraction failed: {type(error).__name__}"
            return None
        if not result:
            if self.llm.is_configured():
                session.llm_error = "LLM extraction returned no valid JSON"
            return None
        updates = result.get("updates", result)
        return updates if isinstance(updates, dict) else None

    def _merge_updates(self, session: DialogSession, updates: dict[str, Any]) -> None:
        for key in REQUIRED_FIELDS:
            value = updates.get(key)
            if not value or session.fields.get(key) or (not self.allow_llm_pii and key in {"client_name", "phone"}):
                continue
            normalized = normalize_llm_update_value(key, value, str(session.fields.get("property_location") or ""))
            if normalized:
                session.fields[key] = normalized

    def _missing_fields(self, session: DialogSession) -> list[str]:
        missing = [key for key in REQUIRED_FIELDS if not session.fields.get(key)]
        if session.fields.get("urgency") and not session.fields.get("preferred_contact_time"):
            missing = [key for key in missing if key != "preferred_contact_time"]
            missing.insert(missing.index("client_name") if "client_name" in missing else 0, "preferred_contact_time")
        return missing

    def _next_question(self, session: DialogSession, field: str) -> str:
        completed = [f"{CONFIRMATION_LABELS[key]} — {format_confirmation_value(session.fields[key])}" for key in REQUIRED_FIELDS if session.fields.get(key)]
        prefix = f"Зафиксировал: {'; '.join(completed[-2:])}. " if completed else ""
        return prefix + (session.last_note + " " if session.last_note else "") + QUESTION_BY_FIELD[field]

    async def _build_record(self, session: DialogSession, input_mode: str) -> dict[str, Any]:
        category = categorize(session.fields)
        priority = prioritize(session.fields)
        summary = str(session.fields.get("request_summary") or "").strip()
        refined = await self._refine_record_with_llm(session, category, priority)
        if refined:
            summary = refined.get("summary") or summary
            if str(refined.get("category") or "") in VALID_CATEGORIES:
                category = str(refined["category"])
            if str(refined.get("priority") or "") in VALID_PRIORITIES:
                priority = str(refined["priority"])
        return build_request_record(fields=session.fields, dialog=session.messages, input_mode=input_mode, is_business_hours=(session.business_hours_status or self.business_hours.status()).is_open, category=category, priority=priority, summary=summary)

    async def _refine_record_with_llm(self, session: DialogSession, category: str, priority: str) -> dict[str, Any] | None:
        try:
            result = await self.llm.complete_json(
                "Ты ассистент службы поддержки агентства недвижимости. Сформируй краткую, деловую карточку ночного обращения. Верни строгий JSON.",
                f"Поля: {fields_for_llm(session.fields, self.allow_llm_pii)}\nПредварительная категория: {category}\nПредварительный приоритет: {priority}\n\nВерни JSON: summary, category, priority. priority должен быть normal, high или urgent. Не добавляй новых фактов.",
            )
        except Exception as error:
            session.llm_error = f"LLM record refinement failed: {type(error).__name__}"
            return None
        if not isinstance(result, dict):
            if self.llm.is_configured():
                session.llm_error = "LLM record refinement returned no valid JSON"
            return None
        return result

    def _public_state(self, session: DialogSession) -> dict[str, Any]:
        priority = prioritize(session.fields)
        return {"status": session.status, "fields": session.fields, "missing_fields": self._missing_fields(session), "last_question_field": session.last_question_field, "saved_record_id": session.saved_record_id, "priority": priority, "priority_label": format_priority(priority), "off_topic_count": len(session.off_topic_messages), "off_topic_messages": session.off_topic_messages, "llm_provider": self.llm.provider, "llm_enabled": self.llm.is_configured(), "llm_allows_pii": self.allow_llm_pii, "llm_error": session.llm_error, "business_hours": (session.business_hours_status or self.business_hours.status()).as_dict()}
