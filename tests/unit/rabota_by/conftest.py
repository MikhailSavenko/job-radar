from pathlib import Path
from unittest.mock import MagicMock

import pytest

from job_radar.adapters.sources.rabota_by import RabotaBySource

FIXTURE_DIR = Path(__file__).parent.parent.parent.resolve() / "fixtures" / "rabota_by"


@pytest.fixture(scope="session")
def rabotaby_single_page_html() -> str:
    return (FIXTURE_DIR / "search_single_page_9_vacancies.html").read_text(
        encoding="utf-8"
    )


@pytest.fixture(scope="session")
def rabotaby_page_with_pagination2() -> str:
    return (FIXTURE_DIR / "search_with_pagination_2_pages.html").read_text(
        encoding="utf-8"
    )


@pytest.fixture(scope="session")
def rabotaby_capcha() -> str:
    return (FIXTURE_DIR / "capcha_rabotaby.html").read_text(encoding="utf-8")


@pytest.fixture
def mock_client() -> MagicMock:
    mock_client = MagicMock()
    return mock_client


@pytest.fixture
def rabota_by_source(mock_client: MagicMock) -> RabotaBySource:
    return RabotaBySource(client=mock_client, search_queries=["text=pytest"])
