from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.domain.business_hours import BusinessHoursStatus


@dataclass
class DialogSession:
    id: str
    created_at: datetime
    status: str = "collecting"
    fields: dict[str, Any] = field(default_factory=dict)
    messages: list[dict[str, str]] = field(default_factory=list)
    last_question_field: str | None = None
    last_note: str | None = None
    off_topic_messages: list[str] = field(default_factory=list)
    saved_record_id: str | None = None
    last_activity_at: datetime | None = None
    llm_error: str | None = None
    business_hours_status: BusinessHoursStatus | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "created_at": self.created_at.isoformat(),
            "status": self.status,
            "fields": self.fields,
            "messages": self.messages,
            "last_question_field": self.last_question_field,
            "last_note": self.last_note,
            "off_topic_messages": self.off_topic_messages,
            "saved_record_id": self.saved_record_id,
            "last_activity_at": self.last_activity_at.isoformat() if self.last_activity_at else None,
            "llm_error": self.llm_error,
            "business_hours_status": self.business_hours_status.as_dict() if self.business_hours_status else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DialogSession":
        raw_status = data.get("business_hours_status")
        return cls(
            id=str(data["id"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            status=str(data.get("status") or "collecting"),
            fields=dict(data.get("fields") or {}),
            messages=list(data.get("messages") or []),
            last_question_field=data.get("last_question_field"),
            last_note=data.get("last_note"),
            off_topic_messages=list(data.get("off_topic_messages") or []),
            saved_record_id=data.get("saved_record_id"),
            last_activity_at=datetime.fromisoformat(data["last_activity_at"]) if data.get("last_activity_at") else None,
            llm_error=data.get("llm_error"),
            business_hours_status=parse_business_hours_status(raw_status) if isinstance(raw_status, dict) else None,
        )


def parse_business_hours_status(data: dict[str, Any]) -> BusinessHoursStatus:
    return BusinessHoursStatus(
        is_open=bool(data.get("is_open")),
        reason=str(data.get("reason") or "unknown"),
        local_time=datetime.fromisoformat(str(data["local_time"])),
        timezone=str(data.get("timezone") or "Europe/Moscow"),
        open_time=str(data.get("open_time") or "09:00"),
        close_time=str(data.get("close_time") or "20:00"),
        working_days=tuple(int(day) for day in data.get("working_days") or (1, 2, 3, 4, 5, 6, 7)),
        holidays=tuple(str(day) for day in data.get("holidays") or ()),
    )

