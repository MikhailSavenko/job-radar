from collections.abc import Iterator
from typing import Protocol

from job_radar.domain.vacancy import Vacancy


class VacancySourcePort(Protocol):
    """Интерфейс (порт) для любого источника вакансии"""

    def fetch_vacancies(self) -> Iterator[Vacancy]:
        """Собирает вакансии по поисковому запросу и коду региона.

        Yields:
            Объекты валидированных вакансий доменной модели.
        """
        ...

    def fetch_urls(self) -> dict[str, str]:
        """Получаем ссылки релевантных вакансий без дублей.

        Returns:
            dict[str, str]: Словарь, где ключ — external_id,
            значение — чистый URL вакансии.
        """
        ...
