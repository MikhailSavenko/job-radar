import logging
import random
import re
import time
from collections.abc import Callable, Iterator

import httpx
from selectolax.lexbor import LexborHTMLParser, LexborNode

from job_radar.adapters.http_client import request_page_with_retry
from job_radar.domain.exceptions import SourceBlockedError
from job_radar.domain.vacancy import Vacancy
from job_radar.ports.vacancy_source import VacancySourcePort

logger = logging.getLogger(__name__)


class RabotaBySource(VacancySourcePort):
    def __init__(
        self,
        client: httpx.Client,
        search_queries: list[str],
        sleep_func: Callable[[], None] | None = None,
    ) -> None:
        self._client = client
        self._search_vacancy = "https://rabota.by/search/vacancy"
        self._vacancy = "https://rabota.by/vacancy"
        self._search_queries = search_queries
        self._items_on_page = "items_on_page=100"
        self._sleep_func = sleep_func or (
            lambda: time.sleep(0.5 + random.random() * 2.5)
        )

    def _max_index_next_page(self, html: str) -> int:
        """Ищет на странице тег пагинации, если есть вернет количество страниц"""
        parser = LexborHTMLParser(html)

        pager_block: LexborNode | None = parser.css_first("nav[data-qa=pager-block]")
        if not pager_block:
            return 0

        pages = []
        node_pages = pager_block.css("a[data-qa=pager-page]")
        for node in node_pages:
            text = node.text(strip=True)
            if text.isdigit():
                pages.append(int(text))

        return max(pages) if pages else 0

    def _validate_html(self, html: str) -> None:
        """Страница с вакансиями или мы словили капчу"""
        parser = LexborHTMLParser(html)
        node_root: LexborNode | None = parser.css_first("#HH-React-Root")

        if not node_root or node_root.attributes.get("data-ssr-status") != "success":
            raise SourceBlockedError(
                "Капча или блокировка источника (ошибка SSR статуса).",
                code_response=200,
            )
        return None

    def _download_page(self, url: str) -> str | None:
        """Скачиваем страницу по url"""
        try:
            self._sleep_func()
            response = request_page_with_retry(
                client=self._client, url=url, method="GET", attempts=3
            )
            response.raise_for_status()

            html = response.text
            self._validate_html(html)
            return html

        except httpx.RequestError:
            logger.error("Сетевой сбой при запросе %s", url, exc_info=True)
            return None

        except httpx.HTTPStatusError as e:
            status_code = e.response.status_code
            if status_code in (429, 403):
                raise SourceBlockedError(
                    "Доступ к сайту запрещен или превышено количество "
                    "разрешенных запросов",
                    code_response=status_code,
                ) from e

            logger.error(
                "Ошибка при попытке получения страницы "
                "вакансий по фильтрам. СТАТУС: %i",
                status_code,
                exc_info=True,
            )
            return None

    def _create_url_search_vacancy_with_filters(self, filters: str) -> str:
        """Получаем строку с фильтрами для посика вакансий,
        очищаем ее, добавляем дефолт фильтры возвращаем строку url"""
        filters = (
            filters.removeprefix("?")
            .removeprefix("&")
            .removesuffix("&")
            .removesuffix("?")
        )
        return f"{self._search_vacancy}?{filters}&{self._items_on_page}"

    def _get_search_page_html(self) -> Iterator[str]:
        """Получаем html страницы с вакансиями по фильтрам одну за одной"""
        for filter_vacancy in self._search_queries:
            base_url = self._create_url_search_vacancy_with_filters(
                filters=filter_vacancy
            )

            first_html = self._download_page(base_url)

            if not first_html:
                continue

            yield first_html

            max_page = self._max_index_next_page(first_html)
            for page in range(1, max_page):
                url = f"{base_url}&page={page}"
                html = self._download_page(url)

                if html:
                    yield html

    def _clear_url(self, url: str) -> tuple[str, str] | None:
        """Достаем external_id из ссылки вакансии и создаем чистую ссылку вакансии"""
        match = re.search(r"/vacancy/(\d+)", url)
        if match:
            external_id = match.group(1)
            clear_url = f"{self._vacancy}/{external_id}"

            return external_id, clear_url

        logger.warning("Не удалось извлечь external_id. Неверный формат URL: %s", url)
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

    def fetch_urls(self) -> dict[str, str]:
        """Получаем ссылки релевантных вакансий без дублей"""
        urls_with_external_id = {}

        for html in self._get_search_page_html():
            clear_urls = self._parse_urls(html)
            urls_with_external_id.update(clear_urls)

        return urls_with_external_id

    def fetch_vacancies(self) -> Iterator[Vacancy]:
        raise NotImplementedError
