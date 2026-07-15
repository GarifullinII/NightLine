from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


HARD_MAX_USER_MESSAGE_LENGTH = 10000


class StartSessionResponse(BaseModel):
    session_id: str
    assistant_reply: str
    state: dict[str, Any]


class UserMessage(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=HARD_MAX_USER_MESSAGE_LENGTH)
    input_mode: Literal["voice", "text"] = "text"


class BotResponse(BaseModel):
    session_id: str
    assistant_reply: str
    completed: bool
    state: dict[str, Any]
    request_record: dict[str, Any] | None = None

__all__ = ["BotResponse", "StartSessionResponse", "UserMessage"]
