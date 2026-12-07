from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest

from job_radar.adapters.sources.rabota_by import RabotaBySource
from job_radar.config import get_settings

FIXTURE_DIR = Path(__file__).parent.resolve() / "fixtures" / "rabota_by"


@pytest.fixture(scope="session")
def search_single_page_9_vacancies_html() -> str:
    return (FIXTURE_DIR / "search_single_page_9_vacancies.html").read_text(
        encoding="utf-8"
    )


@pytest.fixture(scope="session")
def search_page_with_pagination_2_p_first_html() -> str:
    return (FIXTURE_DIR / "search_with_pagination_2_pages.html").read_text(
        encoding="utf-8"
    )


@pytest.fixture(scope="session")
def get_vacancy_page() -> str:
    return (FIXTURE_DIR / "vacancy_page.html").read_text(encoding="utf-8")


@pytest.fixture(autouse=True, scope="function")
def fixture_dels_cache_settings() -> None:
    get_settings.cache_clear()


@pytest.fixture
def mock_client() -> MagicMock:
    mock_client = MagicMock(spec=httpx.Client)
    return mock_client


@pytest.fixture
def response_mock() -> MagicMock:
    mock_response = MagicMock()
    return mock_response


@pytest.fixture
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("time.sleep", lambda _: None)


@pytest.fixture
def rabota_by_source(mock_client: MagicMock) -> RabotaBySource:
    return RabotaBySource(client=mock_client, search_queries=["text=pytest"])


@pytest.fixture
def request_retry_mock(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    mock = MagicMock()
    monkeypatch.setattr(
        "job_radar.adapters.sources.rabota_by.request_page_with_retry", mock
    )
    return mock
