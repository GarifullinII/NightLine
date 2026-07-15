from __future__ import annotations

import asyncio
import contextlib
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.schemas import BotResponse, StartSessionResponse, UserMessage
from app.application.manager import DialogManager
from app.domain.business_hours import BusinessHours
from app.ports.crm import CRMPort
from app.ports.storage import StoragePort


def create_app(*, settings: object, storage: StoragePort, integration: CRMPort, dialog_manager: DialogManager, business_hours: BusinessHours, static_dir: Path) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        retry_task: asyncio.Task[None] | None = None
        if getattr(settings, "crm_outbox_retry_enabled"):
            retry_task = asyncio.create_task(
                integration.retry_forever(
                    getattr(settings, "crm_outbox_retry_interval_seconds"),
                    getattr(settings, "crm_outbox_retry_batch_size"),
                )
            )
        try:
            yield
        finally:
            if retry_task:
                retry_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await retry_task

    app = FastAPI(
        title="NightLine Voice Bot",
        description="MVP голосового бота для фиксации обращений по недвижимости в нерабочее время.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    def require_admin_token(authorization: str | None = Header(default=None), x_admin_token: str | None = Header(default=None)) -> None:
        admin_token = getattr(settings, "admin_token")
        if not admin_token:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin API is disabled: set ADMIN_TOKEN to read saved requests")
        supplied_token = x_admin_token
        if not supplied_token and authorization:
            scheme, _, token = authorization.partition(" ")
            if scheme.lower() == "bearer":
                supplied_token = token.strip()
        if not supplied_token or not secrets.compare_digest(supplied_token, admin_token):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Admin token is required", headers={"WWW-Authenticate": "Bearer"})

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    @app.get("/health")
    async def health() -> dict[str, object]:
        return {
            "status": "ok",
            "llm_provider": dialog_manager.llm.provider,
            "llm_enabled": dialog_manager.llm.is_configured(),
            "business_hours": business_hours.status().as_dict(),
            "crm_outbox_retry_enabled": getattr(settings, "crm_outbox_retry_enabled"),
            "session_store": {"type": "file", "path": str(storage.sessions_dir), "active_memory_sessions": len(dialog_manager.sessions), "multi_worker_locking": "fcntl"},
        }

    @app.post("/api/session", response_model=StartSessionResponse)
    async def start_session() -> StartSessionResponse:
        session_id, reply, state = dialog_manager.start_session()
        return StartSessionResponse(session_id=session_id, assistant_reply=reply, state=state)

    @app.post("/api/message", response_model=BotResponse)
    async def message(payload: UserMessage) -> BotResponse:
        text = payload.text.strip()
        max_length = getattr(settings, "max_message_length")
        if not text:
            raise HTTPException(status_code=400, detail="Message text is required")
        if len(text) > max_length:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=f"Message text is too long. Limit is {max_length} characters")
        session_id, reply, completed, state, request_record = await dialog_manager.handle_message(payload.session_id, text, payload.input_mode)
        return BotResponse(session_id=session_id, assistant_reply=reply, completed=completed, state=state, request_record=request_record)

    @app.get("/api/requests")
    async def list_requests(_: None = Depends(require_admin_token)) -> dict[str, object]:
        return {"items": storage.list_recent()}

    @app.get("/api/integration-events")
    async def list_integration_events(_: None = Depends(require_admin_token)) -> dict[str, object]:
        return {"items": storage.list_integration_events()}

    return app

