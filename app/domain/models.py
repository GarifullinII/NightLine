from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.domain.enums import DealCategory, Priority, RequestStatus, RoutingReason, RoutingSla


class Routing(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team: Literal["real_estate_support"]
    sla: RoutingSla
    reason: RoutingReason


class CrmLeadPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    external_id: str
    title: str
    client_name: Any | None = None
    phone: Any | None = None
    comment: str
    tags: list[str]
    priority: Priority


class NotificationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Literal["manager_queue"]
    text: str


class IntegrationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crm_lead: CrmLeadPayload
    notification: NotificationPayload


class IntegrationDelivery(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: str
    target: str | None = None
    idempotency_key: str | None = None
    attempts: int | None = None
    response_status: int | None = None
    error: str | None = None
    queued: bool | None = None


class RequestRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    created_at: datetime
    status: RequestStatus = RequestStatus.NEW_AFTER_HOURS
    source: str
    summary: str
    category: DealCategory
    priority: Priority
    fields: dict[str, Any]
    routing: Routing
    integration_payload: IntegrationPayload
    integration_delivery: IntegrationDelivery | None = None
    dialog: list[dict[str, str]]
