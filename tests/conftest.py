from unittest.mock import MagicMock

import httpx
import pytest

from job_radar.config import get_settings


@pytest.fixture(autouse=True, scope="function")
def fixture_dels_cache_settings() -> None:
    get_settings.cache_clear()


@pytest.fixture
def mock_client() -> MagicMock:
    mock_client = MagicMock(spec=httpx.Client)
    return mock_client


@pytest.fixture
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("time.sleep", lambda _: None)
