from typing import Protocol

from job_radar.domain.vacancy import Vacancy


class VacancyRepositoryPort(Protocol):
    """Интерфейс (порт) для хранилища вакансий"""

    def save(self, vacancy: Vacancy) -> bool:
        """Идемпотентно сохранить вакансию в базу данных.

        Если вакансия с таким identity уже существует, метод должен
        обновить её поля (например, описание), но не создавать дубликат.

        Args:
            vacancy: Объект доменной модели вакансии.

        Returns:
            True, если это абсолютно новая вакансия для нашей системы.
            False, если вакансия уже была в базе и мы её просто обновили.
        """
        ...

    def exists(self, source: str, external_id: str) -> bool:
        """Проверяет существует ли такая вакансия"""
        ...
