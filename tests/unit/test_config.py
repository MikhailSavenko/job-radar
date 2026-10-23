from pytest import MonkeyPatch

from job_radar.config import Settings


def test_config_default_values(monkeypatch: MonkeyPatch) -> None:
    """Тест конфигурации значений по умолчанию в полной изоляции."""

    monkeypatch.delenv("DEBUG", raising=False)

    settings = Settings(_env_file=None)

    assert isinstance(settings, Settings)


def test_config_overrides_from_env(monkeypatch: MonkeyPatch) -> None:
    """Тест конфигурации проверяет, что переменная окружения переопределяет значение"""
    monkeypatch.setenv("APP_NAME", "Test App Radar")
    monkeypatch.setenv("DEBUG", "True")

    settings = Settings()

    assert settings.app_name == "Test App Radar"
    assert settings.debug
