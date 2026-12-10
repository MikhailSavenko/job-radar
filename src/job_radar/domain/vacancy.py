from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class VacancySource(StrEnum):
    """Источник из которого собираются вакансии"""

    HH = "hh.ru"
    HABR = "habr.com"
    RABOTA_BY = "rabota.by"


class Vacancy(BaseModel):
    model_config = ConfigDict(frozen=True)

    source: VacancySource
    external_id: str = Field(..., description="ID вакансии на стороне агрегатора")
    collected_at: AwareDatetime

    published_at: AwareDatetime | None
    title: str | None
    description: str | None = None
    company: str | None = None
    url: str

    salary_from: int | None = None
    salary_to: int | None = None
    currency: str | None = None

    @property
    def identity(self) -> tuple[VacancySource, str]:
        """Идентификатор вакансии"""
        return self.source, self.external_id

    def has_stop_words(self, stop_words: list[str]) -> bool:
        """Проверяет, содержит ли заголовок вакансии хотя бы одно стоп-слово.

        Поиск выполняется по подстроке без учёта регистра. Пробелы по краям
        стоп-слов удаляются, пустые строки игнорируются.

        Args:
            stop_words: Список стоп-слов для фильтрации заголовка.

        Returns:
            True, если найдено хотя бы одно стоп-слово, иначе False.
        """
        if not self.title:
            return False

        title = self.title.casefold()
        for word in stop_words:
            cleaned = word.strip().casefold()
            if cleaned and cleaned in title:
                return True
        return False
