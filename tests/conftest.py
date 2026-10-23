import pytest

from src.job_radar.config import get_settings


@pytest.fixture(autouse=True, scope="function")
def fixture_dels_cache_settings() -> None:
    get_settings.cache_clear()
