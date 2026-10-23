from collections.abc import Iterator
from typing import Protocol

from job_radar.domain.vacancy import Vacancy


class VacancySourcePort(Protocol):
    """Интерфейс (порт) для любого источника вакансии"""

    def fetch_vacancies(self, query: str, area: int | None = None) -> Iterator[Vacancy]:
        """Собирает вакансии по поисковому запросу и коду региона.

        Args:
            query: Текст поиска (например, "Python developer").
            area: Код региона из системы агрегатора (например, 1 для Москвы).

        Yields:
            Объекты валидированных вакансий доменной модели.
        """
        ...
