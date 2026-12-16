"""Адаптер репозитория вакансий на SQLAlchemy для SQLite."""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, exists, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from job_radar.adapters.db.models import Base, VacancyModel
from job_radar.domain.vacancy import Vacancy


def _utc_now() -> datetime:
    """Возвращает текущее время в UTC."""
    return datetime.now(UTC)


def create_session_factory(database_url: str) -> sessionmaker[Session]:
    """Создаёт фабрику сессий и инициализирует схему БД.

    Для файловой SQLite отсутствующая родительская директория создаётся
    автоматически. Недостающие таблицы создаются при первом обращении.

    Args:
        database_url: URL подключения SQLAlchemy, например `sqlite:///data/job_radar.db`.

    Returns:
        Фабрика сессий, привязанная к созданному engine.
    """
    url = make_url(database_url)
    if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
        Path(str(url.database)).parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(url)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


class SqliteVacancyRepository:
    """Репозиторий вакансий в SQLite, реализующий `VacancyRepositoryPort`.

    Каждая операция выполняется в собственной короткой транзакции.
    """

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        """Инициализирует репозиторий.

        Args:
            session_factory: Фабрика сессий SQLAlchemy.
            clock: Источник текущего времени (UTC) для поля `updated_at`.
                Подменяется в тестах.
        """
        self._session_factory = session_factory
        self._clock = clock

    def exists(self, source: str, external_id: str) -> bool:
        """Проверяет, существует ли вакансия с таким источником и внешним ID.

        Args:
            source: Значение источника вакансии (например, `rabota.by`).
            external_id: ID вакансии на стороне агрегатора.

        Returns:
            True, если вакансия есть в базе, иначе False.
        """
        stmt = select(
            exists().where(
                VacancyModel.source == source,
                VacancyModel.external_id == external_id,
            )
        )
        with self._session_factory() as session:
            return bool(session.scalar(stmt))

    def save(self, vacancy: Vacancy) -> bool:
        """Идемпотентно сохраняет вакансию.

        Новая вакансия добавляется со сброшенными флагами пайплайна. У
        существующей обновляются поля вакансии и `updated_at`, а `collected_at`
        (время первого обнаружения), `is_llm_processed`, `cover_letter` и
        `is_tg_sent` остаются нетронутыми.

        Args:
            vacancy: Доменная модель вакансии.

        Returns:
            True, если вакансия новая, False, если существующая запись обновлена.
        """
        stmt = select(VacancyModel).where(
            VacancyModel.source == vacancy.source.value,
            VacancyModel.external_id == vacancy.external_id,
        )
        with self._session_factory.begin() as session:
            row = session.scalars(stmt).one_or_none()
            if row is None:
                session.add(VacancyModel.from_domain(vacancy))
                return True

            row.published_at = vacancy.published_at
            row.title = vacancy.title
            row.description = vacancy.description
            row.company = vacancy.company
            row.url = vacancy.url
            row.salary_from = vacancy.salary_from
            row.salary_to = vacancy.salary_to
            row.currency = vacancy.currency
            row.updated_at = self._clock()
            return False
