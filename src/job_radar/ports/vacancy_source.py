from typing import Protocol

from job_radar.domain.vacancy import Vacancy


class VacancySourcePort(Protocol):
    """Интерфейс (порт) для любого источника вакансии"""

    def fetch_vacancy(self, external_id: str, url: str) -> Vacancy | None:
        """Загружает страницу вакансии и собирает её доменную модель из JSON-LD.

        Скачивает HTML по указанному URL, извлекает структурированные данные
        из тега `<script type="application/ld+json">` и валидирует их через
        модель `Vacancy`.

        Args:
            external_id: Уникальный идентификатор вакансии на площадке.
            url: Прямая ссылка на страницу вакансии.

        Returns:
            Объект `Vacancy` при успешном парсинге и валидации, или `None`,
            если страницу не удалось загрузить, в ней отсутствует блок JSON-LD
            либо данные не прошли валидацию.

        Raises:
            SourceBlockedError: Если источник заблокировал запрос (статусы 403, 429)
                или вернул страницу с капчей.
        """
        ...

    def fetch_urls(self) -> dict[str, str]:
        """Получаем ссылки релевантных вакансий без дублей.

        Returns:
            dict[str, str]: Словарь, где ключ — external_id,
            значение — чистый URL вакансии.
        """
        ...
