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
