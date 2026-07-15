from pathlib import Path

from app.adapters.crm_webhook import IntegrationClient
from app.adapters.jsonl_storage import RequestStorage
from app.adapters.llm_providers import LLMClient
from app.api.routes import create_app
from app.application.manager import DialogManager
from app.config import get_settings
from app.domain.business_hours import BusinessHours


settings = get_settings()
storage = RequestStorage(settings.data_dir)
integration = IntegrationClient(settings=settings, storage=storage)
business_hours = BusinessHours(
    timezone=settings.company_timezone,
    open_time=settings.business_hours_start,
    close_time=settings.business_hours_end,
    working_days=settings.business_working_days,
    holidays=settings.business_holidays,
)
dialog_manager = DialogManager(
    storage=storage,
    llm=LLMClient(settings),
    integration=integration,
    business_hours=business_hours,
    session_ttl_seconds=settings.session_ttl_seconds,
    max_active_sessions=settings.max_active_sessions,
    allow_llm_pii=settings.llm_allow_pii,
)

app = create_app(
    settings=settings,
    storage=storage,
    integration=integration,
    dialog_manager=dialog_manager,
    business_hours=business_hours,
    static_dir=Path(__file__).resolve().parents[1] / "static",
)

__all__ = ["app"]
