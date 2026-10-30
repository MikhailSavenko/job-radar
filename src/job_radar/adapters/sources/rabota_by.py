from collections.abc import Iterator

import httpx

from job_radar.domain.vacancy import Vacancy
from job_radar.ports.vacancy_source import VacancySourcePort


class RabotaBySource(VacancySourcePort):
    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def fetch_vacancies(self) -> Iterator[Vacancy]:
        raise NotImplementedError
