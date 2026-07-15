from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_host: str = Field(default="127.0.0.1", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    data_dir: Path = Field(default=Path("data"), alias="DATA_DIR")
    admin_token: str | None = Field(default=None, alias="ADMIN_TOKEN")
    session_ttl_seconds: int = Field(default=7200, alias="SESSION_TTL_SECONDS")
    max_active_sessions: int = Field(default=500, alias="MAX_ACTIVE_SESSIONS")
    max_message_length: int = Field(default=2000, alias="MAX_MESSAGE_LENGTH")
    llm_allow_pii: bool = Field(default=False, alias="LLM_ALLOW_PII")
    company_timezone: str = Field(default="Europe/Moscow", alias="COMPANY_TIMEZONE")
    business_hours_start: str = Field(default="09:00", alias="BUSINESS_HOURS_START")
    business_hours_end: str = Field(default="20:00", alias="BUSINESS_HOURS_END")
    business_working_days: str = Field(default="1,2,3,4,5,6,7", alias="BUSINESS_WORKING_DAYS")
    business_holidays: str = Field(default="", alias="BUSINESS_HOLIDAYS")
    crm_webhook_url: str | None = Field(default=None, alias="CRM_WEBHOOK_URL")
    crm_api_token: str | None = Field(default=None, alias="CRM_API_TOKEN")
    crm_timeout_seconds: float = Field(default=5.0, alias="CRM_TIMEOUT_SECONDS")
    crm_retry_attempts: int = Field(default=3, alias="CRM_RETRY_ATTEMPTS")
    crm_outbox_retry_enabled: bool = Field(default=True, alias="CRM_OUTBOX_RETRY_ENABLED")
    crm_outbox_retry_interval_seconds: int = Field(default=60, alias="CRM_OUTBOX_RETRY_INTERVAL_SECONDS")
    crm_outbox_retry_batch_size: int = Field(default=100, alias="CRM_OUTBOX_RETRY_BATCH_SIZE")

    llm_provider: str = Field(default="local", alias="LLM_PROVIDER")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    deepseek_api_key: str | None = Field(default=None, alias="DEEPSEEK_API_KEY")
    openrouter_api_key: str | None = Field(default=None, alias="OPENROUTER_API_KEY")

    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    deepseek_model: str = Field(default="deepseek-chat", alias="DEEPSEEK_MODEL")
    openrouter_model: str = Field(default="openai/gpt-4o-mini", alias="OPENROUTER_MODEL")


@lru_cache
def get_settings() -> Settings:
    return Settings()
