from contextlib import AbstractContextManager, nullcontext
from typing import Any
from unittest.mock import MagicMock

import pytest

from job_radar.adapters.sources.rabota_by import RabotaBySource
from job_radar.domain.exceptions import SourceBlockedError


@pytest.mark.parametrize(
    ("raw_url", "expected_answer"),
    [
        (
            "https://rabota.by/vacancy/139281848?query=python&hhtmFrom=vacancy_search_list",
            ("139281848", "https://rabota.by/vacancy/139281848"),
        ),
        (
            "https://rabota.by/vacancy/139309919?query=python&hhtmFrom=vacancy_search_list",
            ("139309919", "https://rabota.by/vacancy/139309919"),
        ),
        (
            "https://hh.ru/vacancy/138447495?query=python",
            ("138447495", "https://rabota.by/vacancy/138447495"),
        ),
        (
            "https://hh.ru/vacancy/138447496?query=python",
            ("138447496", "https://rabota.by/vacancy/138447496"),
        ),
        (
            "https://hh.ru/vacancy/139304499?query=python",
            ("139304499", "https://rabota.by/vacancy/139304499"),
        ),
        (
            "https://hh.ru/vacancy?query=python",
            None,
        ),
        (
            "https://hh.ru/vacancy/139281848",
            ("139281848", "https://rabota.by/vacancy/139281848"),
        ),
    ],
)
def test_clear_url(
    rabota_by_source: RabotaBySource,
    raw_url: str,
    expected_answer: tuple[str, str] | None,
) -> None:
    assert rabota_by_source._clear_url(raw_url) == expected_answer


def test_parse_urls(
    rabota_by_source: RabotaBySource, search_single_page_9_vacancies_html: str
) -> None:
    result = rabota_by_source._parse_urls(search_single_page_9_vacancies_html)

    assert isinstance(result, dict)
    assert len(result) == 9

    target_id = "139132937"
    assert target_id in result
    assert result[target_id] == f"https://rabota.by/vacancy/{target_id}"


@pytest.mark.parametrize(
    ("fixture_name", "max_index"),
    [
        ("search_page_with_pagination_2_p_first_html", 2),
        ("search_single_page_9_vacancies_html", 0),
    ],
)
def test_max_index_next_page(
    rabota_by_source: RabotaBySource,
    request: pytest.FixtureRequest,
    fixture_name: str,
    max_index: int,
) -> None:
    search_page = request.getfixturevalue(fixture_name)
    max_index_result = rabota_by_source._max_index_next_page(search_page)
    assert max_index_result == max_index


@pytest.mark.parametrize(
    ("fixture_name", "expectation"),
    [
        ("search_single_page_9_vacancies_html", nullcontext()),
        ("get_vacancy_page", nullcontext()),
        ("get_capcha_html", pytest.raises(SourceBlockedError)),
    ],
)
def test_validate_html(
    rabota_by_source: RabotaBySource,
    request: pytest.FixtureRequest,
    fixture_name: str,
    expectation: AbstractContextManager[Any],
) -> None:

    html = request.getfixturevalue(fixture_name)

    with expectation:
        rabota_by_source._validate_html(html)


def test_download_page_return_html_by_url(
    rabota_by_source: RabotaBySource,
    validate_html_mock: MagicMock,
    request_retry_mock: MagicMock,
    response_mock: MagicMock,
    get_vacancy_page: str,
    no_sleep: None,
) -> None:
    url = "https://hh.ru/vacancy/139304499"

    response_mock.text = get_vacancy_page
    request_retry_mock.return_value = response_mock

    result = rabota_by_source._download_page(url=url)

    assert result == get_vacancy_page

    validate_html_mock.assert_called_once_with(get_vacancy_page)
    request_retry_mock.assert_called_once()

    assert url in str(request_retry_mock.call_args)
