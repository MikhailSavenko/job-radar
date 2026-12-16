"""ORM-модели SQLAlchemy для хранилища вакансий."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, Dialect, String, Text, UniqueConstraint, false
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from job_radar.domain.vacancy import Vacancy


class UTCDateTime(TypeDecorator[datetime]):
    """Тип даты и времени, который всегда хранит и возвращает aware-время в UTC.

    SQLite не хранит таймзону, поэтому при чтении драйвер отдаёт naive
    datetime. Этот тип приводит значения к UTC при записи и возвращает
    их с `tzinfo=UTC` при чтении.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        """Приводит значение к UTC перед записью в БД.

        Args:
            value: Исходное значение или None.
            dialect: Диалект БД.

        Returns:
            Время в UTC либо None.

        Raises:
            ValueError: Если передано naive-время (без таймзоны).
        """
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Ожидается datetime с timezone (aware), получено naive-время")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        """Возвращает aware-время в UTC после чтения из БД.

        Args:
            value: Значение из БД (naive для SQLite) или None.
            dialect: Диалект БД.

        Returns:
            Время с `tzinfo=UTC` либо None.
        """
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class Base(DeclarativeBase):
    """Базовый класс ORM-моделей."""


class VacancyModel(Base):
    """Запись о вакансии с состоянием обработки в пайплайне.

    Идентичность вакансии задаётся парой `source` + `external_id`.
    """

    __tablename__ = "vacancies"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_vacancies_source_external_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    source: Mapped[str] = mapped_column(String(32))
    external_id: Mapped[str] = mapped_column(String(64))
    collected_at: Mapped[datetime] = mapped_column(UTCDateTime)
    updated_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)

    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    title: Mapped[str | None] = mapped_column(String(512))
    description: Mapped[str | None] = mapped_column(Text)
    company: Mapped[str | None] = mapped_column(String(512))
    url: Mapped[str] = mapped_column(String(2048))

    salary_from: Mapped[int | None]
    salary_to: Mapped[int | None]
    currency: Mapped[str | None] = mapped_column(String(16))

    is_llm_processed: Mapped[bool] = mapped_column(default=False, server_default=false())
    cover_letter: Mapped[str | None] = mapped_column(Text)
    is_tg_sent: Mapped[bool] = mapped_column(default=False, server_default=false())

    @classmethod
    def from_domain(cls, vacancy: Vacancy) -> "VacancyModel":
        """Создаёт ORM-запись из доменной модели.

        Args:
            vacancy: Доменная модель вакансии.

        Returns:
            Новая несохранённая ORM-запись с флагами пайплайна по умолчанию.
        """
        return cls(source=vacancy.source.value, **cls._domain_values(vacancy))

    @staticmethod
    def _domain_values(vacancy: Vacancy) -> dict[str, Any]:
        """Собирает значения полей вакансии, общие для вставки."""
        return {
            "external_id": vacancy.external_id,
            "collected_at": vacancy.collected_at,
            "published_at": vacancy.published_at,
            "title": vacancy.title,
            "description": vacancy.description,
            "company": vacancy.company,
            "url": vacancy.url,
            "salary_from": vacancy.salary_from,
            "salary_to": vacancy.salary_to,
            "currency": vacancy.currency,
        }
