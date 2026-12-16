from pytest import MonkeyPatch

from job_radar.config import Settings, get_settings


def test_config_overrides_from_env(monkeypatch: MonkeyPatch) -> None:
    """Тест конфигурации проверяет, что переменная окружения переопределяет значение"""
    monkeypatch.setenv("APP_NAME", "Test App Radar")
    monkeypatch.setenv("DEBUG", "True")

    settings = Settings()

    assert settings.app_name == "Test App Radar"
    assert settings.debug


def test_title_stop_words_default_is_empty_list(monkeypatch: MonkeyPatch) -> None:
    """Без переменной окружения и .env стоп-слов нет"""
    monkeypatch.delenv("TITLE_STOP_WORDS", raising=False)

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.title_stop_words == []


def test_title_stop_words_from_env(monkeypatch: MonkeyPatch) -> None:
    """Стоп-слова читаются из окружения как JSON-массив"""
    monkeypatch.setenv("TITLE_STOP_WORDS", '["QA", "системный администратор"]')

    settings = Settings()

    assert settings.title_stop_words == ["QA", "системный администратор"]


def test_title_stop_words_empty_list_from_env(monkeypatch: MonkeyPatch) -> None:
    """Пустой JSON-массив в окружении даёт пустой список"""
    monkeypatch.setenv("TITLE_STOP_WORDS", "[]")

    settings = Settings()

    assert settings.title_stop_words == []


def test_database_url_default_is_sqlite_file_in_data_dir(monkeypatch: MonkeyPatch) -> None:
    """Без переменной окружения и .env используется SQLite-файл в папке data"""
    monkeypatch.delenv("DATABASE_URL", raising=False)

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.database_url.startswith("sqlite:///")
    assert settings.database_url.endswith("data/job_radar.db")


def test_database_url_from_env(monkeypatch: MonkeyPatch) -> None:
    """DATABASE_URL из окружения переопределяет значение по умолчанию"""
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")

    settings = Settings()

    assert settings.database_url == "sqlite:///:memory:"


def test_get_settings_cache_two_objects_is_same() -> None:
    """Два вызова фабрики возвращают один и тот же объект"""
    settings_1 = get_settings()
    settings_2 = get_settings()

    assert settings_1 is settings_2


def test_get_settings_cache_clear(monkeypatch: MonkeyPatch) -> None:
    """После сброса кэша и смены переменной окружения возвращается
    новый объект с новым значением"""
    settings_1 = get_settings()
    get_settings.cache_clear()

    monkeypatch.setenv("APP_NAME", "Test App Radar")
    monkeypatch.setenv("DEBUG", "True")

    settings_2 = get_settings()

    assert settings_1 is not settings_2
    assert settings_2.app_name == "Test App Radar"
    assert settings_2.debug
