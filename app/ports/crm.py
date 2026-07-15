from __future__ import annotations

from typing import Any, Protocol


class CRMPort(Protocol):
    async def deliver_request(self, record: dict[str, Any]) -> dict[str, Any]: ...
    async def retry_pending_requests(self, limit: int | None = None) -> dict[str, int | str]: ...
