from job_radar.config import Settings


def test_app_name_is_correct() -> None:
    """Тривиальный тест для проверки импортов и конфигурации"""
    settings = Settings(app_name="Job Radar")
    assert settings.app_name == "Job Radar"
