from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import Settings
from app.ports.storage import StoragePort
from app.workers.outbox import run_outbox_retry


class IntegrationClient:
    def __init__(self, settings: Settings, storage: StoragePort) -> None:
        self.settings = settings
        self.storage = storage

    async def deliver_request(self, record: dict[str, Any]) -> dict[str, Any]:
        idempotency_key = f"nightline:{record['id']}:crm_lead:v1"
        payload = record["integration_payload"]

        if self.storage.has_integration_event(idempotency_key, "delivered"):
            return {
                "status": "duplicate_skipped",
                "target": self.settings.crm_webhook_url or "local_outbox",
                "idempotency_key": idempotency_key,
                "attempts": 0,
                "queued": False,
            }

        if not self.settings.crm_webhook_url:
            self._append_event(
                record=record,
                idempotency_key=idempotency_key,
                status="queued_local",
                attempts=0,
                response_status=None,
                error="CRM_WEBHOOK_URL is not configured",
            )
            return {
                "status": "queued_local",
                "target": "local_outbox",
                "idempotency_key": idempotency_key,
                "attempts": 0,
                "queued": True,
            }

        attempts = max(1, self.settings.crm_retry_attempts)
        last_error: str | None = None
        last_status: int | None = None

        for attempt in range(1, attempts + 1):
            try:
                response = await self._post(payload, idempotency_key)
                last_status = response.status_code
                if 200 <= response.status_code < 300:
                    self._append_event(
                        record=record,
                        idempotency_key=idempotency_key,
                        status="delivered",
                        attempts=attempt,
                        response_status=response.status_code,
                        error=None,
                    )
                    return {
                        "status": "delivered",
                        "target": self.settings.crm_webhook_url,
                        "idempotency_key": idempotency_key,
                        "attempts": attempt,
                        "response_status": response.status_code,
                        "queued": False,
                    }
                last_error = response.text[:500]
            except httpx.HTTPError as error:
                last_error = str(error)

            if attempt < attempts:
                await asyncio.sleep(min(2 ** (attempt - 1), 5))

        self._append_event(
            record=record,
            idempotency_key=idempotency_key,
            status="failed_queued",
            attempts=attempts,
            response_status=last_status,
            error=last_error or "Unknown CRM delivery error",
        )
        return {
            "status": "failed_queued",
            "target": self.settings.crm_webhook_url,
            "idempotency_key": idempotency_key,
            "attempts": attempts,
            "response_status": last_status,
            "error": last_error,
            "queued": True,
        }

    async def retry_pending_requests(self, limit: int | None = None) -> dict[str, int | str]:
        if not self.settings.crm_webhook_url:
            return {
                "status": "skipped",
                "reason": "CRM_WEBHOOK_URL is not configured",
                "attempted": 0,
                "delivered": 0,
                "queued": 0,
            }

        attempted = 0
        delivered = 0
        queued = 0
        candidates = self.storage.list_delivery_candidates(limit or self.settings.crm_outbox_retry_batch_size)
        for record in candidates:
            attempted += 1
            result = await self.deliver_request(record)
            if result.get("status") in {"delivered", "duplicate_skipped"}:
                delivered += 1
            elif result.get("queued"):
                queued += 1

        return {
            "status": "ok",
            "attempted": attempted,
            "delivered": delivered,
            "queued": queued,
        }

    async def retry_forever(self, interval_seconds: int, batch_size: int) -> None:
        await run_outbox_retry(self, interval_seconds, batch_size)

    async def _post(self, payload: dict[str, Any], idempotency_key: str) -> httpx.Response:
        headers = {
            "Content-Type": "application/json",
            "Idempotency-Key": idempotency_key,
        }
        if self.settings.crm_api_token:
            headers["Authorization"] = f"Bearer {self.settings.crm_api_token}"

        async with httpx.AsyncClient(timeout=self.settings.crm_timeout_seconds) as client:
            return await client.post(
                str(self.settings.crm_webhook_url),
                headers=headers,
                json=payload,
            )

    def _append_event(
        self,
        record: dict[str, Any],
        idempotency_key: str,
        status: str,
        attempts: int,
        response_status: int | None,
        error: str | None,
    ) -> None:
        self.storage.append_integration_event(
            {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "request_id": record["id"],
                "idempotency_key": idempotency_key,
                "status": status,
                "attempts": attempts,
                "target": self.settings.crm_webhook_url or "local_outbox",
                "response_status": response_status,
                "error": error,
                "payload": record["integration_payload"],
            }
        )
