from pathlib import Path
from unittest.mock import MagicMock

import pytest

from job_radar.adapters.sources.rabota_by import RabotaBySource

FIXTURE_DIR = Path(__file__).parent.parent.parent.resolve() / "fixtures" / "rabota_by"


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
def get_capcha_html() -> str:
    return (FIXTURE_DIR / "capcha.html").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def get_vacancy_page() -> str:
    return (FIXTURE_DIR / "vacancy_page.html").read_text(encoding="utf-8")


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


@pytest.fixture
def validate_html_mock(
    rabota_by_source: RabotaBySource, monkeypatch: pytest.MonkeyPatch
) -> MagicMock:
    mock = MagicMock()
    monkeypatch.setattr(rabota_by_source, "_validate_html", mock)
    return mock


@pytest.fixture
def response_mock() -> MagicMock:
    mock_response = MagicMock()
    return mock_response


@pytest.fixture
def request_mock() -> MagicMock:
    mock_request = MagicMock()
    return mock_request


@pytest.fixture
def get_some_url() -> str:
    return "https://hh.ru/vacancy/139304499"
