import json
import logging
from collections.abc import Iterator
from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from unittest.mock import MagicMock, call
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from pytest_mock import MockerFixture

from job_radar.adapters.sources.rabota_by import RabotaBySource
from job_radar.domain.exceptions import SourceBlockedError
from job_radar.domain.vacancy import Vacancy, VacancySource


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


EXTERNAL_ID = "139281848"
VACANCY_URL = f"https://rabota.by/vacancy/{EXTERNAL_ID}"
_MISSING = object()


def _ld_json_script(payload: dict[str, Any] | list[Any] | str) -> str:
    """Оборачивает данные в `<script type="application/ld+json">`.

    Строка вставляется как есть (для моделирования битого JSON).
    """
    body = payload if isinstance(payload, str) else json.dumps(payload)
    return f'<script type="application/ld+json">{body}</script>'


def _page(*scripts: str) -> str:
    return f"<html><head>{''.join(scripts)}</head><body></body></html>"


def _job_posting(**overrides: Any) -> dict[str, Any]:
    """Базовый валидный JobPosting; значения `_MISSING` удаляют поле."""
    payload: dict[str, Any] = {
        "@type": "JobPosting",
        "title": "Python разработчик",
        "description": "<p>Описание <b>вакансии</b></p>",
        "datePosted": "2025-01-02T10:00:00+03:00",
        "hiringOrganization": {"@type": "Organization", "name": "ACME"},
    }
    payload.update(overrides)
    return {key: value for key, value in payload.items() if value is not _MISSING}


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        pytest.param("<p>Текст</p>", "Текст", id="simple_paragraph"),
        pytest.param(
            '<p>See <a href="https://example.com/x">link</a> here</p>',
            "See link here",
            id="link_is_replaced_with_text",
        ),
        pytest.param(
            "<p><b>bold</b> <strong>strong</strong> <em>em</em> <i>it</i></p>",
            "bold strong em it",
            id="emphasis_removed",
        ),
        pytest.param(
            "<p>First</p><p>Second</p>",
            "First\n\nSecond",
            id="paragraphs_separated",
        ),
        pytest.param("  <p>  padded  </p>  ", "padded", id="outer_spaces_stripped"),
    ],
)
def test_clear_html_to_text_strips_tags_links_and_emphasis(
    rabota_by_source: RabotaBySource, html: str, expected: str
) -> None:
    assert rabota_by_source._clear_html_to_text(html) == expected


def test_clear_html_to_text_keeps_list_items(
    rabota_by_source: RabotaBySource,
) -> None:
    result = rabota_by_source._clear_html_to_text("<ul><li>one</li><li>two</li></ul>")

    assert result is not None
    lines = [line.strip() for line in result.splitlines() if line.strip()]
    assert lines == ["* one", "* two"]
    assert "<" not in result


@pytest.mark.parametrize(
    "html",
    [
        pytest.param(None, id="none"),
        pytest.param("", id="empty_string"),
        pytest.param("   ", id="spaces_only"),
        pytest.param("<p>   </p><br/>", id="tags_with_spaces_only"),
        pytest.param("<div></div>", id="empty_tag"),
        pytest.param("&nbsp;", id="nbsp_entity"),
    ],
)
def test_clear_html_to_text_returns_none_for_empty_input(
    rabota_by_source: RabotaBySource, html: str | None
) -> None:
    assert rabota_by_source._clear_html_to_text(html) is None


def test_parse_vacancy_returns_vacancy(rabota_by_source: RabotaBySource) -> None:
    html = _page(_ld_json_script(_job_posting()))

    before = datetime.now(UTC)
    result = rabota_by_source._parse_vacancy(
        html=html, external_id=EXTERNAL_ID, url=VACANCY_URL
    )
    after = datetime.now(UTC)

    assert isinstance(result, Vacancy)
    assert result.source == VacancySource.RABOTA_BY
    assert result.external_id == EXTERNAL_ID
    assert result.url == VACANCY_URL
    assert result.title == "Python разработчик"
    assert result.description == "Описание вакансии"
    assert result.company == "ACME"
    assert result.published_at == datetime(
        2025, 1, 2, 10, 0, tzinfo=timezone(timedelta(hours=3))
    )
    assert before <= result.collected_at <= after


def test_parse_vacancy_picks_job_posting_not_first_script(
    rabota_by_source: RabotaBySource,
) -> None:
    html = _page(
        _ld_json_script({"@type": "BreadcrumbList", "itemListElement": []}),
        _ld_json_script(""),
        _ld_json_script('{"@type": "JobPosting",'),
        _ld_json_script(_job_posting(title="Нужная вакансия")),
        _ld_json_script(_job_posting(title="Вторая вакансия")),
    )

    result = rabota_by_source._parse_vacancy(
        html=html, external_id=EXTERNAL_ID, url=VACANCY_URL
    )

    assert result is not None
    assert result.title == "Нужная вакансия"
    assert result.company == "ACME"


@pytest.mark.parametrize(
    "html",
    [
        pytest.param("<html><body><p>No data</p></body></html>", id="no_scripts"),
        pytest.param(
            '<script type="application/json">'
            '{"@type": "JobPosting", "title": "T"}</script>',
            id="other_script_type",
        ),
        pytest.param(
            _page(_ld_json_script({"@type": "BreadcrumbList", "itemListElement": []})),
            id="breadcrumb_list_only",
        ),
        pytest.param(
            _page(_ld_json_script([{"@type": "JobPosting", "title": "T"}])),
            id="json_list_instead_of_dict",
        ),
        pytest.param(_page(_ld_json_script("")), id="empty_script"),
    ],
)
def test_parse_vacancy_returns_none_without_job_posting(
    rabota_by_source: RabotaBySource, html: str
) -> None:
    result = rabota_by_source._parse_vacancy(
        html=html, external_id=EXTERNAL_ID, url=VACANCY_URL
    )

    assert result is None


@pytest.mark.parametrize(
    "broken_json",
    [
        pytest.param('{"@type": "JobPosting",', id="truncated_json"),
        pytest.param("not a json", id="not_json"),
        pytest.param("{'@type': 'JobPosting'}", id="single_quotes"),
    ],
)
def test_parse_vacancy_invalid_json_returns_none(
    rabota_by_source: RabotaBySource, broken_json: str
) -> None:
    html = _page(_ld_json_script(broken_json))

    result = rabota_by_source._parse_vacancy(
        html=html, external_id=EXTERNAL_ID, url=VACANCY_URL
    )

    assert result is None


@pytest.mark.parametrize(
    "hiring_organization",
    [
        pytest.param(_MISSING, id="missing"),
        pytest.param(None, id="none"),
        pytest.param("ACME", id="string"),
        pytest.param(["ACME"], id="list_of_str"),
        pytest.param([{"name": "ACME"}], id="list_of_dict"),
    ],
)
def test_parse_vacancy_company_is_none_when_hiring_organization_invalid(
    rabota_by_source: RabotaBySource, hiring_organization: Any
) -> None:
    html = _page(_ld_json_script(_job_posting(hiringOrganization=hiring_organization)))

    result = rabota_by_source._parse_vacancy(
        html=html, external_id=EXTERNAL_ID, url=VACANCY_URL
    )

    assert isinstance(result, Vacancy)
    assert result.company is None
    assert result.title == "Python разработчик"
    assert result.description == "Описание вакансии"


@pytest.mark.parametrize(
    "date_posted",
    [
        pytest.param("not-a-date", id="garbage"),
        pytest.param("2025-13-45T10:00:00+03:00", id="impossible_date"),
        pytest.param("2025-01-02T10:00:00", id="naive_datetime_without_timezone"),
    ],
)
def test_parse_vacancy_invalid_date_posted_returns_none_and_logs(
    rabota_by_source: RabotaBySource,
    caplog: pytest.LogCaptureFixture,
    date_posted: str,
) -> None:
    html = _page(_ld_json_script(_job_posting(datePosted=date_posted)))

    with caplog.at_level(logging.WARNING):
        result = rabota_by_source._parse_vacancy(
            html=html, external_id=EXTERNAL_ID, url=VACANCY_URL
        )

    assert result is None
    assert len(caplog.records) == 1, "No log when ValidationError."
    assert caplog.records[0].levelno == logging.WARNING
    assert EXTERNAL_ID in caplog.records[0].getMessage()


def test_parse_vacancy_without_date_posted_still_creates_vacancy(
    rabota_by_source: RabotaBySource,
) -> None:
    html = _page(_ld_json_script(_job_posting(datePosted=_MISSING)))

    result = rabota_by_source._parse_vacancy(
        html=html, external_id=EXTERNAL_ID, url=VACANCY_URL
    )

    assert isinstance(result, Vacancy)
    assert result.published_at is None
    assert result.company == "ACME"


def _make_vacancy() -> Vacancy:
    return Vacancy(
        source=VacancySource.RABOTA_BY,
        external_id=EXTERNAL_ID,
        collected_at=datetime.now(UTC),
        published_at=None,
        title="Python разработчик",
        url=VACANCY_URL,
    )


def test_fetch_urls_merges_pages_without_duplicates(
    rabota_by_source: RabotaBySource, mocker: MockerFixture
) -> None:
    url_1 = "https://rabota.by/vacancy/1"
    url_2 = "https://rabota.by/vacancy/2"
    url_3 = "https://rabota.by/vacancy/3"

    mocker.patch.object(
        rabota_by_source,
        "_get_search_page_html",
        return_value=iter(["<html1>", "<html2>"]),
    )
    parse_urls_mock = mocker.patch.object(
        rabota_by_source,
        "_parse_urls",
        side_effect=[
            {"1": url_1, "2": url_2},
            {"2": url_2, "3": url_3},
        ],
    )

    result = rabota_by_source.fetch_urls()

    assert result == {"1": url_1, "2": url_2, "3": url_3}
    assert len(result) == 3
    assert parse_urls_mock.mock_calls == [call("<html1>"), call("<html2>")]


def test_fetch_urls_returns_empty_dict_when_no_pages(
    rabota_by_source: RabotaBySource, mocker: MockerFixture
) -> None:
    mocker.patch.object(
        rabota_by_source, "_get_search_page_html", return_value=iter([])
    )
    parse_urls_mock = mocker.patch.object(rabota_by_source, "_parse_urls")

    result = rabota_by_source.fetch_urls()

    assert result == {}
    parse_urls_mock.assert_not_called()


def test_fetch_urls_propagates_source_blocked_error(
    rabota_by_source: RabotaBySource, mocker: MockerFixture
) -> None:
    def pages_then_block() -> Iterator[str]:
        yield "<html1>"
        raise SourceBlockedError("blocked", code_response=429)

    mocker.patch.object(
        rabota_by_source, "_get_search_page_html", return_value=pages_then_block()
    )
    parse_urls_mock = mocker.patch.object(
        rabota_by_source,
        "_parse_urls",
        return_value={"1": "https://rabota.by/vacancy/1"},
    )

    with pytest.raises(SourceBlockedError) as exc_info:
        rabota_by_source.fetch_urls()

    assert exc_info.value.code_response == 429
    parse_urls_mock.assert_called_once_with("<html1>")


def test_fetch_vacancy_returns_parsed_vacancy(
    rabota_by_source: RabotaBySource, mocker: MockerFixture
) -> None:
    vacancy = _make_vacancy()
    download_mock = mocker.patch.object(
        rabota_by_source, "_download_page", return_value="<html>"
    )
    parse_mock = mocker.patch.object(
        rabota_by_source, "_parse_vacancy", return_value=vacancy
    )

    result = rabota_by_source.fetch_vacancy(external_id=EXTERNAL_ID, url=VACANCY_URL)

    assert result is vacancy
    download_mock.assert_called_once_with(url=VACANCY_URL)
    parse_mock.assert_called_once_with(
        html="<html>", url=VACANCY_URL, external_id=EXTERNAL_ID
    )


def test_fetch_vacancy_returns_none_when_page_not_downloaded(
    rabota_by_source: RabotaBySource, mocker: MockerFixture
) -> None:
    download_mock = mocker.patch.object(
        rabota_by_source, "_download_page", return_value=None
    )
    parse_mock = mocker.patch.object(rabota_by_source, "_parse_vacancy")

    result = rabota_by_source.fetch_vacancy(external_id=EXTERNAL_ID, url=VACANCY_URL)

    assert result is None
    download_mock.assert_called_once_with(url=VACANCY_URL)
    parse_mock.assert_not_called()


def test_fetch_vacancy_propagates_source_blocked_error(
    rabota_by_source: RabotaBySource, mocker: MockerFixture
) -> None:
    mocker.patch.object(
        rabota_by_source,
        "_download_page",
        side_effect=SourceBlockedError("blocked", code_response=403),
    )
    parse_mock = mocker.patch.object(rabota_by_source, "_parse_vacancy")

    with pytest.raises(SourceBlockedError) as exc_info:
        rabota_by_source.fetch_vacancy(external_id=EXTERNAL_ID, url=VACANCY_URL)

    assert exc_info.value.code_response == 403
    parse_mock.assert_not_called()
