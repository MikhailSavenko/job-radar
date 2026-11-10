import pytest

from job_radar.adapters.sources.rabota_by import RabotaBySource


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
    ],
)
def test_clear_url(
    rabota_by_source: RabotaBySource, raw_url: str, expected_answer: tuple[str, str]
) -> None:
    assert rabota_by_source._clear_url(raw_url) == expected_answer


def test_parse_urls(
    rabota_by_source: RabotaBySource, search_single_page_9_vacancies_html: str
) -> None:
    result = rabota_by_source._parse_urls(search_single_page_9_vacancies_html)

    assert len(result) == 9
    assert isinstance(result, dict)
    assert "139132937" in result
    assert result["139132937"] == "https://rabota.by/vacancy/139132937"


def test_max_index_next_page(
    rabota_by_source: RabotaBySource, search_page_with_pagination_2_p_first_html: str
) -> None:
    max_index = rabota_by_source._max_index_next_page(
        search_page_with_pagination_2_p_first_html
    )
    assert max_index == 2
