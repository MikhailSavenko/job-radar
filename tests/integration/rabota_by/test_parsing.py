import logging
from unittest.mock import MagicMock

import httpx
import pytest

from job_radar.adapters.sources.rabota_by import RabotaBySource


def test_get_search_page_html(
    rabota_by_source: RabotaBySource,
    request_retry_mock: MagicMock,
    search_single_page_9_vacancies_html: str,
    search_page_with_pagination_2_p_first_html: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    search_queries = [
        "text=helloworld",  # скачивание вернуло None
        "area=16&search_field=name",  # 1 страницу
        "experience=between1And3&work_format=REMOTE",  # с пагинацией 2 страницы
    ]
    request_retry_mock.side_effect = [
        httpx.RequestError("Request Error return None"),
        MagicMock(text=search_single_page_9_vacancies_html),
        MagicMock(text=search_page_with_pagination_2_p_first_html),
        MagicMock(text=search_single_page_9_vacancies_html),
    ]
    rabota_by_source._search_queries = search_queries

    result = list(rabota_by_source._get_search_page_html())

    assert result == [
        search_single_page_9_vacancies_html,
        search_page_with_pagination_2_p_first_html,
        search_single_page_9_vacancies_html,
    ]

    assert len(caplog.records) == 1, "No log when raise RequestError."
    assert caplog.records[0].levelno == logging.ERROR
