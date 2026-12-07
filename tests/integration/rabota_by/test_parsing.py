import logging
import re
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import httpx
import pytest

from job_radar.adapters.sources.rabota_by import RabotaBySource
from job_radar.domain.vacancy import Vacancy, VacancySource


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


def test_fetch_vacancy_from_real_page(
    rabota_by_source: RabotaBySource,
    request_retry_mock: MagicMock,
    no_sleep: None,
    get_vacancy_page: str,
) -> None:
    external_id = "139486395"
    url = f"https://rabota.by/vacancy/{external_id}"
    request_retry_mock.return_value = MagicMock(text=get_vacancy_page)

    vacancy = rabota_by_source.fetch_vacancy(external_id=external_id, url=url)

    request_retry_mock.assert_called_once()
    assert request_retry_mock.call_args.kwargs["url"] == url

    assert isinstance(vacancy, Vacancy)
    assert vacancy.source == VacancySource.RABOTA_BY
    assert vacancy.external_id == external_id
    assert vacancy.url == url
    assert vacancy.title == "Python разработчик (full-stack)"
    assert vacancy.company == "Марк Формэль. Офис"
    assert vacancy.published_at == datetime(
        2026, 11, 13, 18, 9, 17, 923000, tzinfo=timezone(timedelta(hours=3))
    )
    assert vacancy.collected_at.tzinfo is not None

    description = vacancy.description
    assert description is not None
    assert description.startswith("Крупный и успешный холдинг компаний Mark Formelle")
    assert "Обязанности:" in description
    assert "FastAPI" in description
    assert re.search(r"</?(p|ul|li|strong|em|br)\b", description) is None
    assert "<" not in description
    assert ">" not in description
