from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from job_radar.adapters.db.models import VacancyModel
from job_radar.adapters.db.sqlite_vacancy_repository import (
    SqliteVacancyRepository,
    create_session_factory,
)
from job_radar.domain.vacancy import Vacancy, VacancySource
from job_radar.ports.vacancy_repository import VacancyRepositoryPort

from .conftest import FakeClock

MakeVacancy = Callable[..., Vacancy]
MINSK = timezone(timedelta(hours=3))


def _count(session_factory: sessionmaker[Session]) -> int:
    with session_factory() as session:
        return session.scalar(select(func.count()).select_from(VacancyModel)) or 0


def _get_row(
    session_factory: sessionmaker[Session],
    source: str = "rabota.by",
    external_id: str = "1",
) -> VacancyModel:
    with session_factory() as session:
        return session.scalars(
            select(VacancyModel).where(
                VacancyModel.source == source,
                VacancyModel.external_id == external_id,
            )
        ).one()


def test_repository_conforms_to_port(repository: SqliteVacancyRepository) -> None:
    """Адаптер структурно соответствует порту"""
    port: VacancyRepositoryPort = repository

    assert port is repository


# ---------- exists ----------


def test_exists_false_on_empty_db(repository: SqliteVacancyRepository) -> None:
    """В пустой БД вакансии нет"""
    assert repository.exists("rabota.by", "1") is False


def test_exists_true_after_save(
    repository: SqliteVacancyRepository, make_vacancy: MakeVacancy
) -> None:
    """После сохранения вакансия находится"""
    repository.save(make_vacancy())

    assert repository.exists("rabota.by", "1") is True


def test_exists_false_for_other_source(
    repository: SqliteVacancyRepository, make_vacancy: MakeVacancy
) -> None:
    """Тот же external_id у другого источника — другая вакансия"""
    repository.save(make_vacancy())

    assert repository.exists(VacancySource.HH.value, "1") is False


def test_exists_false_for_other_external_id(
    repository: SqliteVacancyRepository, make_vacancy: MakeVacancy
) -> None:
    """Тот же источник, но другой external_id — другая вакансия"""
    repository.save(make_vacancy())

    assert repository.exists("rabota.by", "2") is False


def test_exists_unknown_source_returns_false(repository: SqliteVacancyRepository) -> None:
    """Неизвестный источник не приводит к исключению"""
    assert repository.exists("unknown.site", "1") is False


# ---------- save: новая вакансия ----------


def test_save_new_returns_true_and_creates_row(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """Новая вакансия: save возвращает True и создаёт одну запись"""
    assert repository.save(make_vacancy()) is True
    assert _count(session_factory) == 1


def test_save_new_persists_all_domain_fields(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """Все поля доменной модели сохраняются корректно"""
    vacancy = make_vacancy()

    repository.save(vacancy)

    row = _get_row(session_factory)
    assert row.source == "rabota.by"
    assert row.external_id == "1"
    assert row.collected_at == vacancy.collected_at
    assert row.published_at == vacancy.published_at
    assert row.title == "Python разработчик"
    assert row.description == "Описание вакансии"
    assert row.company == "ACME"
    assert row.url == "https://rabota.by/vacancy/1"
    assert row.salary_from == 1000
    assert row.salary_to == 2000
    assert row.currency == "USD"


def test_save_new_has_default_pipeline_state(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """У новой вакансии флаги пайплайна сброшены, updated_at пуст"""
    repository.save(make_vacancy())

    row = _get_row(session_factory)
    assert row.is_llm_processed is False
    assert row.cover_letter is None
    assert row.is_tg_sent is False
    assert row.updated_at is None


def test_save_new_with_optional_fields_none(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """Вакансия с пустыми необязательными полями сохраняется"""
    vacancy = make_vacancy(
        published_at=None,
        title=None,
        description=None,
        company=None,
        salary_from=None,
        salary_to=None,
        currency=None,
    )

    assert repository.save(vacancy) is True

    row = _get_row(session_factory)
    assert row.published_at is None
    assert row.title is None
    assert row.description is None
    assert row.company is None
    assert row.salary_from is None
    assert row.salary_to is None
    assert row.currency is None


# ---------- save: повторное сохранение ----------


def test_save_existing_returns_false_without_duplicate(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """Повторное сохранение: False и никаких дубликатов"""
    assert repository.save(make_vacancy()) is True
    assert repository.save(make_vacancy()) is False
    assert _count(session_factory) == 1


def test_save_existing_updates_domain_fields(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """При повторном сохранении обновляются поля вакансии"""
    repository.save(make_vacancy())

    repository.save(
        make_vacancy(
            title="Senior Python",
            description="Новое описание",
            company="NewCo",
            url="https://rabota.by/vacancy/1?new",
            published_at=datetime(2026, 4, 2, 8, 0, tzinfo=UTC),
            salary_from=3000,
            salary_to=4000,
            currency="EUR",
        )
    )

    row = _get_row(session_factory)
    assert row.title == "Senior Python"
    assert row.description == "Новое описание"
    assert row.company == "NewCo"
    assert row.url == "https://rabota.by/vacancy/1?new"
    assert row.published_at == datetime(2026, 4, 2, 8, 0, tzinfo=UTC)
    assert row.salary_from == 3000
    assert row.salary_to == 4000
    assert row.currency == "EUR"


def test_save_existing_keeps_collected_at(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """collected_at хранит время первого обнаружения и не перезаписывается"""
    first_seen = datetime(2026, 4, 1, 8, 0, tzinfo=UTC)
    repository.save(make_vacancy(collected_at=first_seen))

    repository.save(make_vacancy(collected_at=datetime(2026, 4, 20, 8, 0, tzinfo=UTC)))

    assert _get_row(session_factory).collected_at == first_seen


def test_save_existing_sets_updated_at(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
    clock: FakeClock,
) -> None:
    """При обновлении updated_at получает текущее время UTC"""
    repository.save(make_vacancy())
    assert _get_row(session_factory).updated_at is None

    repository.save(make_vacancy(description="v2"))

    row = _get_row(session_factory)
    assert row.updated_at == clock.now
    assert row.updated_at is not None
    assert row.updated_at.tzinfo == UTC


def test_save_existing_updates_updated_at_every_time(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
    clock: FakeClock,
) -> None:
    """Каждое следующее обновление сдвигает updated_at"""
    repository.save(make_vacancy())
    repository.save(make_vacancy(description="v2"))
    clock.now = clock.now + timedelta(hours=1)

    repository.save(make_vacancy(description="v3"))

    assert _get_row(session_factory).updated_at == clock.now


def test_save_existing_keeps_pipeline_state(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """Флаги пайплайна и cover_letter не сбрасываются при обновлении"""
    repository.save(make_vacancy())
    with session_factory.begin() as session:
        row = session.scalars(select(VacancyModel)).one()
        row.is_llm_processed = True
        row.is_tg_sent = True
        row.cover_letter = "Здравствуйте!"

    assert repository.save(make_vacancy(description="Обновлённое описание")) is False

    row = _get_row(session_factory)
    assert row.description == "Обновлённое описание"
    assert row.is_llm_processed is True
    assert row.is_tg_sent is True
    assert row.cover_letter == "Здравствуйте!"


def test_save_same_external_id_different_sources_are_distinct(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """Одинаковый external_id у разных источников — две разные вакансии"""
    assert repository.save(make_vacancy(source=VacancySource.HH)) is True
    assert repository.save(make_vacancy(source=VacancySource.RABOTA_BY)) is True
    assert _count(session_factory) == 2


# ---------- UTC ----------


def test_datetimes_are_returned_as_aware_utc(
    repository: SqliteVacancyRepository,
    session_factory: sessionmaker[Session],
    make_vacancy: MakeVacancy,
) -> None:
    """Время с другой таймзоной читается как тот же момент в UTC"""
    collected = datetime(2026, 4, 1, 11, 0, tzinfo=MINSK)
    published = datetime(2026, 3, 31, 11, 0, tzinfo=MINSK)

    repository.save(make_vacancy(collected_at=collected, published_at=published))

    row = _get_row(session_factory)
    assert row.collected_at == collected
    assert row.collected_at.tzinfo == UTC
    assert row.collected_at.hour == 8
    assert row.published_at == published
    assert row.published_at is not None
    assert row.published_at.tzinfo == UTC


# ---------- схема и инфраструктура ----------


def test_unique_constraint_on_source_and_external_id(
    session_factory: sessionmaker[Session], make_vacancy: MakeVacancy
) -> None:
    """Уникальность (source, external_id) гарантируется на уровне БД"""
    vacancy = make_vacancy()

    with pytest.raises(IntegrityError), session_factory.begin() as session:
        session.add(VacancyModel.from_domain(vacancy))
        session.add(VacancyModel.from_domain(vacancy))


def test_create_session_factory_creates_missing_directory(tmp_path: Path) -> None:
    """Отсутствующая родительская папка создаётся вместе с файлом БД"""
    db_file = tmp_path / "nested" / "dir" / "db.sqlite3"

    factory = create_session_factory(f"sqlite:///{db_file}")
    try:
        assert db_file.exists()
        assert _count(factory) == 0
    finally:
        factory.kw["bind"].dispose()


def test_data_persists_between_session_factories(
    db_path: Path,
    repository: SqliteVacancyRepository,
    make_vacancy: MakeVacancy,
) -> None:
    """Данные доступны через новую фабрику, созданную на тот же файл"""
    repository.save(make_vacancy())

    other_factory = create_session_factory(f"sqlite:///{db_path}")
    try:
        assert SqliteVacancyRepository(other_factory).exists("rabota.by", "1") is True
    finally:
        other_factory.kw["bind"].dispose()
