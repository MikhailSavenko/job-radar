import logging
from contextlib import AbstractContextManager, nullcontext
from typing import Any
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlparse

import httpx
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
    get_some_url: str,
    no_sleep: None,
) -> None:

    response_mock.text = get_vacancy_page
    request_retry_mock.return_value = response_mock

    result = rabota_by_source._download_page(url=get_some_url)

    assert result == get_vacancy_page

    validate_html_mock.assert_called_once_with(get_vacancy_page)
    request_retry_mock.assert_called_once()

    assert get_some_url in str(request_retry_mock.call_args)


def test_download_page_request_error(
    rabota_by_source: RabotaBySource,
    validate_html_mock: MagicMock,
    request_retry_mock: MagicMock,
    get_some_url: str,
    caplog: pytest.LogCaptureFixture,
    no_sleep: None,
) -> None:

    request_retry_mock.side_effect = httpx.RequestError("Request Error")
    with caplog.at_level(logging.ERROR):
        result = rabota_by_source._download_page(url=get_some_url)

    assert result is None
    validate_html_mock.assert_not_called()

    assert len(caplog.records) == 1, "No log when raise RequestError."
    assert caplog.records[0].levelno == logging.ERROR
    assert get_some_url in caplog.records[0].message


@pytest.mark.parametrize("status", (429, 403))
def test_download_page_response_429_403(
    status: int,
    rabota_by_source: RabotaBySource,
    validate_html_mock: MagicMock,
    request_retry_mock: MagicMock,
    response_mock: MagicMock,
    request_mock: MagicMock,
    get_some_url: str,
    no_sleep: None,
) -> None:

    response_mock.status_code = status
    request_retry_mock.side_effect = httpx.HTTPStatusError(
        request=request_mock, message="Source Block Status", response=response_mock
    )

    with pytest.raises(SourceBlockedError):
        rabota_by_source._download_page(get_some_url)

    validate_html_mock.assert_not_called()


@pytest.mark.parametrize("status", (404, 500))
def test_download_page_response_4xx_5xx(
    status: int,
    rabota_by_source: RabotaBySource,
    validate_html_mock: MagicMock,
    request_retry_mock: MagicMock,
    response_mock: MagicMock,
    request_mock: MagicMock,
    get_some_url: str,
    caplog: pytest.LogCaptureFixture,
    no_sleep: None,
) -> None:
    response_mock.status_code = status
    request_retry_mock.side_effect = httpx.HTTPStatusError(
        request=request_mock, message="4xx/5xx status error", response=response_mock
    )

    result = rabota_by_source._download_page(get_some_url)

    assert result is None
    validate_html_mock.assert_not_called()

    assert len(caplog.records) == 1, "No log when raise HTTPStatusError."
    assert caplog.records[0].levelno == logging.ERROR


@pytest.mark.parametrize(
    ("filters", "expected_params"),
    [
        pytest.param(
            "area=16&search_field=name&enable_snippets=true&text=python&experience=noExperience&experience=between1And3",
            {
                "area": ["16"],
                "search_field": ["name"],
                "text": ["python"],
                "experience": ["noExperience", "between1And3"],
                "items_on_page": ["100"],
                "enable_snippets": ["false"],
            },
            id="basic_filters_with_multiple_experience",
        ),
        pytest.param(
            "https://rabota.by?area=1002&text=python",
            {
                "text": ["python"],
                "area": ["1002"],
                "items_on_page": ["100"],
                "enable_snippets": ["false"],
            },
            id="full_url_input",
        ),
        pytest.param(
            "text=Python разработчик&work_format=REMOTE",
            {
                "text": ["Python разработчик"],
                "work_format": ["REMOTE"],
                "items_on_page": ["100"],
                "enable_snippets": ["false"],
            },
            id="cyrillic_text_and_remote",
        ),
        pytest.param(
            "text=python&area=&unknown_key=123",
            {
                "text": ["python"],
                "items_on_page": ["100"],
                "enable_snippets": ["false"],
            },
            id="empty_and_unknown_params",
        ),
        pytest.param(
            "",
            {
                "items_on_page": ["100"],
                "enable_snippets": ["false"],
            },
            id="empty_str",
        ),
        pytest.param(
            "area=113&search_field=name&"
            "text=python&experience=noExperience&experience=between1And3&work_format=REMOTE",
            {
                "area": ["113"],
                "search_field": ["name"],
                "text": ["python"],
                "experience": ["noExperience", "between1And3"],
                "items_on_page": ["100"],
                "enable_snippets": ["false"],
                "work_format": ["REMOTE"],
            },
            id="good_filters",
        ),
        pytest.param(
            "https://rabota.by/search/vacancy?area=1002&search_field=name&search_field=company_name&"
            "search_field=description&enable_snippets=false&hhtmSourceLabel=vacancy_search_list&"
            "hhtmSource=vacancy_search_list&hhtmFrom=vacancy_search_list&hhtmFromLabel=drawer_filter&"
            "text=python+developer&work_format=ON_SITE",
            {
                "area": ["1002"],
                "search_field": ["name", "company_name", "description"],
                "text": ["python developer"],
                "items_on_page": ["100"],
                "enable_snippets": ["false"],
                "work_format": ["ON_SITE"],
            },
            id="url from web site",
        ),
    ],
)
def test_create_url_vacancy_with_filters(
    rabota_by_source: RabotaBySource,
    filters: str,
    expected_params: dict[str, list[str]],
) -> None:

    result = rabota_by_source._create_url_search_vacancy_with_filters(filters)
    parsed = urlparse(result)

    assert (
        f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        == "https://rabota.by/search/vacancy"
    )
    assert parse_qs(parsed.query) == expected_params
