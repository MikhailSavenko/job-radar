from pathlib import Path
from unittest.mock import MagicMock

import pytest

from job_radar.adapters.sources.rabota_by import RabotaBySource

FIXTURE_DIR = Path(__file__).parent.parent.parent.resolve() / "fixtures"


@pytest.fixture(scope="session")
def rabotaby_single_html() -> str:
    return (FIXTURE_DIR / "search_single_page_rabotaby.html").read_text(
        encoding="utf-8"
    )


@pytest.fixture(scope="session")
def rabotaby_pages_with_pagination2() -> str:
    return (FIXTURE_DIR / "search_pages_rabotaby_with_pagination2.html").read_text(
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
