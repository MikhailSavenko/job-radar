from functools import cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    search_queries: list[str] = ["text=python"]
    title_stop_words: list[str] = []

    app_name: str = "Job Radar"
    debug: bool = False

    database_url: str = f"sqlite:///{BASE_DIR / 'data' / 'job_radar.db'}"

    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = "openai/gpt-4o-mini"
    llm_api_key: SecretStr

    user_agent: str = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36"
    )
    accept: str = (
        "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,"
        "image/webp,image/apng,*/*;q=0.8,"
        "application/signed-exchange;v=b3;q=0.7"
    )
    accept_language: str = "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7"


@cache
def get_settings() -> Settings:
    """Фабрика для получения настроек приложения.

    Благодаря декоратору @cache, файл .env прочитается только ОДИН раз
    при первом вызове функции. Все последующие вызовы будут мгновенно
    возвращать один и тот же объект из памяти."""

    return Settings()
