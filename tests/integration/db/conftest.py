from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from job_radar.adapters.db.sqlite_vacancy_repository import (
    SqliteVacancyRepository,
    create_session_factory,
)
from job_radar.domain.vacancy import Vacancy, VacancySource

INITIAL_NOW = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)


class FakeClock:
    """Управляемые часы для проверки `updated_at`."""

    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "test.db"


@pytest.fixture
def session_factory(db_path: Path) -> Iterator[sessionmaker[Session]]:
    factory = create_session_factory(f"sqlite:///{db_path}")
    yield factory
    factory.kw["bind"].dispose()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(INITIAL_NOW)


@pytest.fixture
def repository(session_factory: sessionmaker[Session], clock: FakeClock) -> SqliteVacancyRepository:
    return SqliteVacancyRepository(session_factory, clock=clock)


@pytest.fixture
def make_vacancy() -> Callable[..., Vacancy]:
    def _make(**overrides: Any) -> Vacancy:
        data: dict[str, Any] = {
            "source": VacancySource.RABOTA_BY,
            "external_id": "1",
            "collected_at": datetime(2026, 4, 1, 8, 0, tzinfo=UTC),
            "published_at": datetime(2026, 3, 31, 8, 0, tzinfo=UTC),
            "title": "Python разработчик",
            "description": "Описание вакансии",
            "company": "ACME",
            "url": "https://rabota.by/vacancy/1",
            "salary_from": 1000,
            "salary_to": 2000,
            "currency": "USD",
        }
        data.update(overrides)
        return Vacancy(**data)

    return _make
