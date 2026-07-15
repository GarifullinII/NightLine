from __future__ import annotations

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import httpx

from app.config import Settings
from app.adapters.crm_webhook import IntegrationClient
from app.adapters.jsonl_storage import RequestStorage
from app.domain.request_records import build_request_record


class FakeIntegrationClient(IntegrationClient):
    def __init__(self, settings: Settings, storage: RequestStorage) -> None:
        super().__init__(settings, storage)
        self.posts: list[tuple[dict[str, object], str]] = []

    async def _post(self, payload: dict[str, object], idempotency_key: str) -> httpx.Response:
        self.posts.append((payload, idempotency_key))
        return httpx.Response(200)


class IntegrationRetryTest(unittest.TestCase):
    def test_retry_pending_requests_delivers_saved_request_without_delivered_event(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            storage = RequestStorage(Path(tmp_dir))
            settings = Settings(
                DATA_DIR=tmp_dir,
                CRM_WEBHOOK_URL="https://crm.test/webhook",
                CRM_RETRY_ATTEMPTS=1,
            )
            client = FakeIntegrationClient(settings, storage)
            record = build_request_record(
                fields={
                    "request_summary": "Нужна помощь с покупкой",
                    "deal_type": "покупка",
                },
                dialog=[],
                input_mode="text",
            )
            storage.append(record)

            result = asyncio.run(client.retry_pending_requests(limit=10))

            self.assertEqual(result["attempted"], 1)
            self.assertEqual(result["delivered"], 1)
            self.assertEqual(len(client.posts), 1)
            self.assertTrue(
                storage.has_integration_event(
                    f"nightline:{record['id']}:crm_lead:v1",
                    "delivered",
                )
            )


if __name__ == "__main__":
    unittest.main()
