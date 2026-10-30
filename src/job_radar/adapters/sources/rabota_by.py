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
        search_queries: list[str],
    ) -> None:
        self._client = client
        self._search_vacancy = "https://rabota.by/search/vacancy?"
        self._search_queries = search_queries
        self._vacancy = "https://rabota.by/vacancy/"

    def _get_search_page_html(self) -> Iterator[str]:
        """Получаем html страницы с вакансиями по фильтрам одну за одной"""

        for filter_vacancy in self._search_queries:
            # Нужна проверка на капчи и на ошибки запроса
            response = self._client.get(self._search_vacancy + filter_vacancy)
            html = response.text

            yield html

    def _clear_url(self, url: str) -> tuple[str, str] | None:
        """Достаем external_id из ссылки вакансии и создаем чистую ссылку вакансии"""
        match = re.search(r"/vacancy/(\d+)", url)
        if match:
            external_id = match.group(1)
            clear_url = self._vacancy + external_id

            return external_id, clear_url

        return None

    def _parse_urls(self, html: str) -> dict[str, str]:
        """Парсит страницу, ищет ссылки на вакансии и очищает их,
        дедубликация за счет dict"""
        clear_urls = {}

        parser = LexborHTMLParser(html)
        nodes: list[LexborNode] = parser.css("a[data-qa=serp-item__title]")

        for node in nodes:
            if (url := node.attributes.get("href")) and (data := self._clear_url(url)):
                external_id, clear_url = data
                clear_urls[external_id] = clear_url

        return clear_urls

    def fetch_urls(self) -> list[dict[str, str]]:
        """Получаем ссылки релевантных вакансий без дублей"""
        urls_with_external_id = []

        for html in self._get_search_page_html():
            clear_urls = self._parse_urls(html)
            urls_with_external_id.append(clear_urls)

        return urls_with_external_id

    def fetch_vacancies(self) -> Iterator[Vacancy]:
        raise NotImplementedError
