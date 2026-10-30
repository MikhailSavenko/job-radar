from functools import cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    search_queries: list[str] = ["text=python"]

    app_name: str = "Job Radar"
    debug: bool = False


@cache
def get_settings() -> Settings:
    """Фабрика для получения настроек приложения.

    Благодаря декоратору @cache, файл .env прочитается только ОДИН раз
    при первом вызове функции. Все последующие вызовы будут мгновенно
    возвращать один и тот же объект из памяти."""

    return Settings()
