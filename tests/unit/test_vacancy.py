from datetime import UTC, datetime

import pytest

from job_radar.domain.vacancy import Vacancy, VacancySource


def _make_vacancy(title: str | None) -> Vacancy:
    return Vacancy(
        source=VacancySource.RABOTA_BY,
        external_id="1",
        collected_at=datetime.now(UTC),
        published_at=None,
        title=title,
        url="https://rabota.by/vacancy/1",
    )


@pytest.mark.parametrize(
    ("title", "stop_words"),
    [
        ("Python QA инженер", ["QA"]),
        ("Тестировщик Python", ["тестировщик"]),
        ("python devops", ["DevOps"]),
        ("ПРЕПОДАВАТЕЛЬ Python", ["преподаватель"]),
        ("Python Преподаватель", ["ПРЕПОДАВАТЕЛЬ"]),
        ("Системный администратор Linux", ["системный администратор"]),
        ("Python DevOps инженер", ["QA", "DevOps"]),
        ("Автотестирование на Python", ["тестирование", "автотестирование"]),
        ("Python QA инженер", [" QA "]),
        ("Python QA инженер", ["", "QA"]),
        ("Python разработчик", ["", "   ", "разработчик"]),
    ],
)
def test_has_stop_words_found(title: str, stop_words: list[str]) -> None:
    """Стоп-слово найдено в заголовке независимо от регистра и пробелов вокруг"""
    vacancy = _make_vacancy(title)

    assert vacancy.has_stop_words(stop_words) is True


@pytest.mark.parametrize(
    ("title", "stop_words"),
    [
        ("Python разработчик", ["QA", "DevOps"]),
        ("Python разработчик", []),
        ("Python разработчик", [""]),
        ("Python разработчик", ["", "   "]),
        ("Python разработчик", ["\t", "\n"]),
        ("Python разработчик", ["системный администратор"]),
        ("", ["QA"]),
        (None, ["QA"]),
        (None, []),
        (None, [""]),
    ],
)
def test_has_stop_words_not_found(title: str | None, stop_words: list[str]) -> None:
    """Совпадений нет, заголовок пуст или None, стоп-слова пусты"""
    vacancy = _make_vacancy(title)

    assert vacancy.has_stop_words(stop_words) is False


def test_has_stop_words_does_not_change_vacancy() -> None:
    """Проверка не изменяет заголовок вакансии и переданный список"""
    vacancy = _make_vacancy("Python QA")
    stop_words = [" QA ", ""]

    vacancy.has_stop_words(stop_words)

    assert vacancy.title == "Python QA"
    assert stop_words == [" QA ", ""]
