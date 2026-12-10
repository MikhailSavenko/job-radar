"""Сценарий сбора новых вакансий из источника."""

import logging

from job_radar.domain.vacancy import Vacancy, VacancySource
from job_radar.ports.vacancy_repository import VacancyRepositoryPort
from job_radar.ports.vacancy_source import VacancySourcePort

logger = logging.getLogger(__name__)


class CollectVacanciesUseCase:
    """Собирает новые вакансии из источника и сохраняет их в репозиторий.

    Для каждой ссылки, полученной от источника, пропускает уже известные
    вакансии, скачивает новые, отсеивает вакансии со стоп-словами в заголовке
    и сохраняет остальные сразу после получения.
    """

    def __init__(
        self,
        source_port: VacancySourcePort,
        repository: VacancyRepositoryPort,
        source: VacancySource,
        stop_words: list[str] | None = None,
    ) -> None:
        """Инициализирует сценарий сбора вакансий.

        Args:
            source_port: Порт источника вакансий.
            repository: Порт хранилища вакансий.
            source: Идентификатор источника, используемый при проверке
                существования вакансии в хранилище.
            stop_words: Стоп-слова для фильтрации по заголовку. Если не
                переданы, фильтрация не выполняется.
        """
        self._source_port = source_port
        self._repository = repository
        self._source = source
        self._stop_words = stop_words or []

    def execute(self) -> list[Vacancy]:
        """Собирает и сохраняет новые вакансии.

        Returns:
            Список новых сохранённых вакансий в порядке выдачи источника.
            Вакансии, которые уже существовали, не прошли фильтр по
            стоп-словам, не были загружены или для которых `save()` вернул
            False, в список не попадают.

        Raises:
            SourceBlockedError: Если источник заблокировал запрос. Ранее
                сохранённые вакансии остаются в хранилище.
        """
        urls = self._source_port.fetch_urls()
        saved: list[Vacancy] = []

        for external_id, url in urls.items():
            if self._repository.exists(self._source.value, external_id):
                continue

            vacancy = self._source_port.fetch_vacancy(external_id, url)
            if vacancy is None:
                logger.warning("Не удалось получить вакансию %s (%s)", external_id, url)
                continue

            if vacancy.has_stop_words(self._stop_words):
                logger.debug("Вакансия %s отсеяна по стоп-словам: %s", external_id, vacancy.title)
                continue

            if self._repository.save(vacancy):
                saved.append(vacancy)

        return saved
