from __future__ import annotations

from typing import Any, Protocol


class LLMPort(Protocol):
    provider: str

    def is_configured(self) -> bool: ...
    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any] | None: ...
