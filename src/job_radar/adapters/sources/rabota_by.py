import json
import logging
import random
import re
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urlencode

import html2text
import httpx
from pydantic import ValidationError
from selectolax.lexbor import LexborHTMLParser, LexborNode

from job_radar.adapters.http_client import request_page_with_retry
from job_radar.domain.exceptions import SourceBlockedError
from job_radar.domain.vacancy import Vacancy, VacancySource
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
        self._ALLOWED_FILTER_KEYS = {
            "text",
            "area",
            "experience",
            "search_field",
            "work_format",
        }
        self._DEFAULT_FILTER_PARAMS = {
            "items_on_page": 100,
            "enable_snippets": "false",  # подсветка слов по поиску
        }
        self._sleep_func = sleep_func or (lambda: time.sleep(random.uniform(1.3, 4)))

    def _max_index_next_page(self, html: str) -> int:
        """Определяет общее количество страниц выдачи по блоку пагинации в HTML.

        Args:
            html: Сырой HTML-код страницы с результатами поиска.

        Returns:
            int: Максимальный номер страницы из пагинатора или 0,
            если блок пагинации отсутствует.
        """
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
        """Проверяет, что HTML содержит успешный SSR-рендер страницы, а не капчу.

        Args:
            html: Сырой HTML-код ответа сервера.

        Raises:
            SourceBlockedError: Если корневой узел #HH-React-Root отсутствует
            или его атрибут data-ssr-status не равен 'success'.
        """
        parser = LexborHTMLParser(html)
        node_root: LexborNode | None = parser.css_first("#HH-React-Root")

        if not node_root or node_root.attributes.get("data-ssr-status") != "success":
            raise SourceBlockedError(
                "Капча или блокировка источника (ошибка SSR статуса).",
                code_response=200,
            )
        return None

    def _download_page(self, url: str) -> str | None:
        """Загружает HTML-страницу с задержкой, ретраями и проверкой ответа.

        Args:
            url: Целевой URL-адрес страницы.

        Returns:
            str | None: HTML-код страницы или None при сетевой ошибке
            или статусе ответа, отличном от 2xx (кроме 403 и 429).

        Raises:
            SourceBlockedError: При получении ответа со статусом 403 или 429
            (а также при обнаружении капчи в _validate_html).
        """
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
        """Формирует URL для поиска вакансий с заданными фильтрами и лимитом выдачи.

        Args:
            filters: Строка GET-параметров фильтрации.

        Returns:
            str: Полный URL поисковой выдачи с очищенными параметрами.
        """

        query_part = (filters or "").split("?", 1)[-1]
        raw_params = parse_qs(query_part, keep_blank_values=False)

        clean_params: dict[str, Any] = {
            key: values
            for key, values in raw_params.items()
            if key in self._ALLOWED_FILTER_KEYS
        }
        clean_params.update(self._DEFAULT_FILTER_PARAMS)

        clean_query = urlencode(clean_params, doseq=True)

        return f"{self._search_vacancy}?{clean_query}"

    def _get_search_page_html(self) -> Iterator[str]:
        """Постранично загружает HTML-страницы выдачи по всем поисковым запросам.

        Yields:
            str: Сырой HTML-код очередной страницы с результатами поиска.
        """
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
        """Извлекает ID вакансии и формирует нормализованный URL.

        Args:
            url: Исходная ссылка на вакансию (может содержать GET-параметры).

        Returns:
            tuple[str, str] | None: Кортеж (external_id, clear_url) или None,
            если идентификатор вакансии не найден.
        """
        match = re.search(r"/vacancy/(\d+)", url)
        if match:
            external_id = match.group(1)
            clear_url = f"{self._vacancy}/{external_id}"

            return external_id, clear_url

        logger.warning("Не удалось извлечь external_id. Неверный формат URL: %s", url)
        return None

    def _parse_urls(self, html: str) -> dict[str, str]:
        """Извлекает из HTML и очищает уникальные ссылки на вакансии.

        Args:
            html: Сырой HTML-код страницы с результатами поиска.

        Returns:
            dict[str, str]: Словарь формата {external_id: clear_url}.
        """
        clear_urls = {}

        parser = LexborHTMLParser(html)

        nodes: list[LexborNode] = parser.css("a[data-qa=serp-item__title]")

        for node in nodes:
            if (url := node.attributes.get("href")) and (data := self._clear_url(url)):
                external_id, clear_url = data
                clear_urls[external_id] = clear_url

        return clear_urls

    def _clear_html_to_text(self, html: str | None) -> str | None:
        """Конвертирует HTML-строку в очищенный от тегов и форматирования текст.

        Args:
            html: Исходный фрагмент HTML или `None`.

        Returns:
            Очищенный текст без Markdown-разметки и ссылок, или `None`,
            если входная строка пуста или не содержит текста.
        """
        if not html:
            return None

        h = html2text.HTML2Text()
        h.body_width = 0
        h.ignore_links = True
        h.ignore_emphasis = True

        return h.handle(html).strip() or None

    def _parse_vacancy(self, html: str, external_id: str, url: str) -> Vacancy | None:
        """Извлекает данные вакансии из JSON-LD в HTML и собирает модель `Vacancy`.

        Ищет на странице блок `<script type="application/ld+json">` с типом
        `JobPosting`, очищает HTML-описание и валидирует поля через доменную модель.

        Args:
            html: Исходный HTML-код страницы вакансии.
            external_id: Уникальный идентификатор вакансии на площадке.
            url: Прямая ссылка на страницу вакансии.

        Returns:
            Объект `Vacancy` при успешном парсинге и валидации, или `None`,
            если разметка `JobPosting` не найдена либо данные невалидны.
        """
        parser = LexborHTMLParser(html)
        nodes: list[LexborNode] = parser.css('script[type="application/ld+json"]')

        job_data: dict[str, Any] | None = None

        for node in nodes:
            row_json = node.text(strip=True)

            if not row_json:
                continue

            try:
                data = json.loads(row_json)
            except json.JSONDecodeError:
                continue

            if isinstance(data, dict) and data.get("@type") == "JobPosting":
                job_data = data
                break

        if not job_data:
            return None

        time_now = datetime.now(UTC)
        description = job_data.get("description")
        published_at = job_data.get("datePosted")
        title = job_data.get("title")
        clean_description: str | None = self._clear_html_to_text(description)

        hiring_org = job_data.get("hiringOrganization")
        company = hiring_org.get("name") if isinstance(hiring_org, dict) else None

        try:
            return Vacancy(
                source=VacancySource.RABOTA_BY,
                external_id=external_id,
                collected_at=time_now,
                published_at=published_at,
                title=title,
                description=clean_description,
                company=company,
                url=url,
            )
        except ValidationError as exc:
            logger.warning("Ошибка валидации вакансии %s: %s", external_id, exc)
            return None

    def fetch_urls(self) -> dict[str, str]:
        urls_with_external_id = {}

        for html in self._get_search_page_html():
            clear_urls = self._parse_urls(html)
            urls_with_external_id.update(clear_urls)

        return urls_with_external_id

    def fetch_vacancy(self, external_id: str, url: str) -> Vacancy | None:
        html = self._download_page(url=url)

        if not html:
            return None

        vacancy = self._parse_vacancy(html=html, url=url, external_id=external_id)

        return vacancy
