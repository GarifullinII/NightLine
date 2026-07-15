from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import Settings


class LLMClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def provider(self) -> str:
        return self.settings.llm_provider.lower().strip()

    def is_configured(self) -> bool:
        if self.provider == "openai":
            return bool(self.settings.openai_api_key)
        if self.provider == "deepseek":
            return bool(self.settings.deepseek_api_key)
        if self.provider == "openrouter":
            return bool(self.settings.openrouter_api_key)
        return False

    def _provider_config(self) -> tuple[str, str, str]:
        if self.provider == "openai":
            return (
                "https://api.openai.com/v1/chat/completions",
                self.settings.openai_api_key or "",
                self.settings.openai_model,
            )
        if self.provider == "deepseek":
            return (
                "https://api.deepseek.com/v1/chat/completions",
                self.settings.deepseek_api_key or "",
                self.settings.deepseek_model,
            )
        if self.provider == "openrouter":
            return (
                "https://openrouter.ai/api/v1/chat/completions",
                self.settings.openrouter_api_key or "",
                self.settings.openrouter_model,
            )
        raise RuntimeError(f"Unsupported LLM provider: {self.provider}")

    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any] | None:
        if not self.is_configured():
            return None

        url, api_key, model = self._provider_config()
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if self.provider == "openrouter":
            headers["HTTP-Referer"] = "http://localhost:8000"
            headers["X-Title"] = "NightLine After-Hours Voice Bot"

        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
        }
        if self.provider == "openai":
            payload["response_format"] = {"type": "json_object"}

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")
            if start >= 0 and end > start:
                return json.loads(content[start : end + 1])
        return None
