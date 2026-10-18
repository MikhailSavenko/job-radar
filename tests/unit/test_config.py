from pytest import MonkeyPatch

from job_radar.config import Settings


def test_config_default_values() -> None:
    """Тест конфингурации значений по умолчанию при чистом окружении"""
    settings = Settings()

    assert settings.app_name == "Job Radar"
    assert not settings.debug


def test_config_overrides_from_env(monkeypatch: MonkeyPatch) -> None:
    """Тест конфигурации проверяет, что переменная окружения переопределяет значение"""
    monkeypatch.setenv("APP_NAME", "Test App Radar")
    monkeypatch.setenv("DEBUG", "True")

    settings = Settings()

    assert settings.app_name == "Test App Radar"
    assert settings.debug
