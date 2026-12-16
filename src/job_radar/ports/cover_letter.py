from typing import Protocol

from job_radar.domain.cover_letter import CoverLetter
from job_radar.domain.vacancy import Vacancy


class CoverLetterGeneratorPort(Protocol):
    """Интерфейс (порт) для генерации сопроводительных писем"""

    def generate(self, vacancy: Vacancy) -> CoverLetter:
        """Генерирует сопроводительное письмо для вакансии"""
        ...
