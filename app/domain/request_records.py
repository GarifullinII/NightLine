from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from app.domain.models import RequestRecord
from app.domain.priority import VALID_CATEGORIES, VALID_PRIORITIES, categorize, format_priority, prioritize, routing_sla
from app.domain.validators import validate_category, validate_input_mode, validate_priority


def build_request_record(
    *,
    fields: dict[str, Any],
    dialog: list[dict[str, str]],
    input_mode: str,
    is_business_hours: bool = False,
    category: str | None = None,
    priority: str | None = None,
    summary: str | None = None,
) -> dict[str, Any]:
    validate_input_mode(input_mode)
    resolved_category = category or categorize(fields)
    resolved_priority = priority or prioritize(fields)
    validate_category(resolved_category)
    validate_priority(resolved_priority)
    resolved_summary = summary if summary is not None else str(fields.get("request_summary") or "").strip()

    created_at = datetime.now(timezone.utc)
    record_id = f"NL-{created_at.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    intake_status = "new_business_hours" if is_business_hours else "new_after_hours"
    intake_tag = "business-hours" if is_business_hours else "after-hours"
    routing_reason = "business_hours_voice_intake" if is_business_hours else "after_hours_voice_intake"
    raw_record = {
        "id": record_id,
        "created_at": created_at.isoformat(),
        "status": intake_status,
        "source": f"web_{input_mode}",
        "summary": resolved_summary,
        "category": resolved_category,
        "priority": resolved_priority,
        "fields": fields,
        "routing": {
            "team": "real_estate_support",
            "sla": routing_sla(resolved_priority),
            "reason": routing_reason,
        },
        "integration_payload": {
            "crm_lead": {
                "external_id": record_id,
                "title": f"Ночное обращение: {resolved_category}",
                "client_name": fields.get("client_name"),
                "phone": fields.get("phone"),
                "comment": resolved_summary,
                "tags": [intake_tag, "voice-bot", resolved_category],
                "priority": resolved_priority,
            },
            "notification": {
                "channel": "manager_queue",
                "text": f"{record_id}: {resolved_summary}",
            },
        },
        "dialog": dialog,
    }
    return RequestRecord.model_validate(raw_record).model_dump(mode="json", exclude_none=True)
