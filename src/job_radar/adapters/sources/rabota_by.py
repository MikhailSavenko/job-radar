import re
from collections.abc import Iterator

import httpx
from selectolax.lexbor import LexborHTMLParser, LexborNode

from job_radar.domain.vacancy import Vacancy
from job_radar.ports.vacancy_source import VacancySourcePort


class RabotaBySource(VacancySourcePort):
    def __init__(
        self,
        client: httpx.Client,
        parser: type[LexborHTMLParser],
        search_queries: list[str],
    ) -> None:
        self._client = client
        self._parser = parser
        self._domain = "https://rabota.by/search/vacancy?"
        self._search_queries = search_queries
        self._domain_vacancy = "https://rabota.by/vacancy/"

    def _get_search_page_html(self) -> Iterator[str]:
        """Получаем html страницы с вакансиями по фильтрам одну за одной"""

        for filter_vacancy in self._search_queries:
            # Нужна проверка на капчи и на ошибки запроса
            response = self._client.get(self._domain + filter_vacancy)
            html = response.text

            yield html

    def _clear_url(self, url: str) -> str:
        """Достаем external_id из url вакансии и создаем чистую ссылку вакансии"""
        match = re.search(r"/vacancy/(\d+)", url)
        if match:
            external_id = match.group(1)
            clear_url = self._domain_vacancy + external_id

            return clear_url
        return ""

    def fetch_urls(self) -> list[str]:
        """Получаем ссылки релевантных вакансий"""
        urls = []

        for html in self._get_search_page_html():
            nodes: list[LexborNode] = self._parser(html).css(
                "a[data-qa=serp-item__title]"
            )
            for node in nodes:
                url = node.attributes.get("href", "")
                if url:
                    clear_url = self._clear_url(url)
                    if clear_url:
                        urls.append(clear_url)

        return urls

    def fetch_vacancies(self) -> Iterator[Vacancy]:
        raise NotImplementedError
