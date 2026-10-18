from job_radar.config import settings


def test_app_name_is_correct() -> None:
    """Тривиальный тест для проверки импортов и конфигурации"""
    assert settings.APP_NAME == "Job Radar"
