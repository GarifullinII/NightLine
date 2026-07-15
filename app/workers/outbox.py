from __future__ import annotations

import asyncio

from app.ports.crm import CRMPort


async def run_outbox_retry(client: CRMPort, interval_seconds: int, batch_size: int) -> None:
    interval = max(5, interval_seconds)
    while True:
        await asyncio.sleep(interval)
        await client.retry_pending_requests(batch_size)
