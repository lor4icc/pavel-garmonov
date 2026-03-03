"""Конфигурация приложения через переменные окружения."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки API и Telegram."""

    app_name: str = "InduTranslator"
    database_url: str = "postgresql+psycopg2://postgres:postgres@db:5432/indutranslator"
    telegram_bot_token: str = ""
    telegram_worker_chat_id: int | None = None
    telegram_economist_chat_id: int | None = None
    telegram_manager_chat_id: int | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
