from functools import cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "Job Radar"
    debug: bool = False


@cache
def get_settings() -> Settings:
    """Фабрика для получения настроек приложения.

    Благодаря декоратору @cache, файл .env прочитается только ОДИН раз
    при первом вызове функции. Все последующие вызовы будут мгновенно
    возвращать один и тот же объект из памяти."""

    return Settings()
