from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class VacancySource(StrEnum):
    """Источник из которого собираются вакансии"""

    HH = "hh.ru"
    HABR = "habr.com"


class Vacancy(BaseModel):
    model_config = ConfigDict(frozen=True)

    source: VacancySource
    external_id: str = Field(..., description="ID вакансии на стороне агрегатора")
    datetime_parse_vacancy: AwareDatetime

    datetime_create_vacancy: AwareDatetime
    title: str = "Не получилось достать название."
    description: str = "Не получилось достать описание."
    company: str = "Не получилось достать название компании."
    url: str

    salary_from: int | None = None
    salary_to: int | None = None
    currency: str | None = None

    @property
    def identity(self) -> tuple[VacancySource, str]:
        """Идентификатор вакансии"""
        return self.source, self.external_id
