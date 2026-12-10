from datetime import UTC, datetime
from unittest.mock import MagicMock, call

import pytest

from job_radar.domain.exceptions import SourceBlockedError
from job_radar.domain.vacancy import Vacancy, VacancySource
from job_radar.ports.vacancy_repository import VacancyRepositoryPort
from job_radar.ports.vacancy_source import VacancySourcePort
from job_radar.use_cases.collect_vacancies import CollectVacanciesUseCase

SOURCE = VacancySource.RABOTA_BY
STOP_WORDS = ["QA", "DevOps"]


def _url(external_id: str) -> str:
    return f"https://rabota.by/vacancy/{external_id}"


def _make_vacancy(external_id: str, title: str | None = "Python разработчик") -> Vacancy:
    return Vacancy(
        source=SOURCE,
        external_id=external_id,
        collected_at=datetime.now(UTC),
        published_at=None,
        title=title,
        url=_url(external_id),
    )


def _setup_source(mock_source_port: MagicMock, vacancies: list[Vacancy]) -> None:
    """Настраивает мок источника: fetch_urls и fetch_vacancy по списку вакансий."""
    by_id = {v.external_id: v for v in vacancies}
    mock_source_port.fetch_urls.return_value = {v.external_id: v.url for v in vacancies}
    mock_source_port.fetch_vacancy.side_effect = lambda external_id, url: by_id[external_id]


@pytest.fixture
def mock_source_port() -> MagicMock:
    return MagicMock(spec=VacancySourcePort)


@pytest.fixture
def mock_repo() -> MagicMock:
    repo = MagicMock(spec=VacancyRepositoryPort)
    repo.exists.return_value = False
    repo.save.return_value = True
    return repo


@pytest.fixture
def use_case(mock_source_port: MagicMock, mock_repo: MagicMock) -> CollectVacanciesUseCase:
    return CollectVacanciesUseCase(
        source_port=mock_source_port,
        repository=mock_repo,
        source=SOURCE,
        stop_words=STOP_WORDS,
    )


def test_returns_new_vacancies(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock
) -> None:
    """Все ссылки новые: возвращаются все сохранённые вакансии в порядке fetch_urls"""
    vacancies = [_make_vacancy("1"), _make_vacancy("2"), _make_vacancy("3")]
    _setup_source(mock_source_port, vacancies)

    result = use_case.execute()

    assert result == vacancies


def test_skips_existing_vacancies(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """Для уже существующих вакансий не скачивается страница и не вызывается save"""
    _setup_source(mock_source_port, [_make_vacancy("1"), _make_vacancy("2")])
    mock_repo.exists.return_value = True

    result = use_case.execute()

    assert result == []
    mock_source_port.fetch_vacancy.assert_not_called()
    mock_repo.save.assert_not_called()


def test_mixed_existing_and_new(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """Из смеси существующих и новых вакансий возвращаются только новые"""
    vacancies = [_make_vacancy("1"), _make_vacancy("2"), _make_vacancy("3")]
    _setup_source(mock_source_port, vacancies)
    mock_repo.exists.side_effect = lambda source, external_id: external_id == "2"

    result = use_case.execute()

    assert result == [vacancies[0], vacancies[2]]
    assert mock_source_port.fetch_vacancy.call_count == 2


def test_exists_called_with_source_value_and_external_id(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """exists вызывается со строковым значением источника и external_id"""
    _setup_source(mock_source_port, [_make_vacancy("1"), _make_vacancy("2")])

    use_case.execute()

    assert mock_repo.exists.call_args_list == [
        call("rabota.by", "1"),
        call("rabota.by", "2"),
    ]


def test_fetch_vacancy_called_with_id_and_url(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock
) -> None:
    """fetch_vacancy получает external_id и url из fetch_urls"""
    _setup_source(mock_source_port, [_make_vacancy("1"), _make_vacancy("2")])

    use_case.execute()

    assert mock_source_port.fetch_vacancy.call_args_list == [
        call("1", _url("1")),
        call("2", _url("2")),
    ]


def test_empty_fetch_urls_returns_empty_list(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """Пустой результат fetch_urls даёт пустой список без обращений к репозиторию"""
    mock_source_port.fetch_urls.return_value = {}

    result = use_case.execute()

    assert result == []
    mock_repo.exists.assert_not_called()
    mock_source_port.fetch_vacancy.assert_not_called()
    mock_repo.save.assert_not_called()


def test_vacancy_with_stop_words_not_saved(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """Вакансия со стоп-словом в заголовке не сохраняется и не возвращается"""
    _setup_source(mock_source_port, [_make_vacancy("1", "Python QA инженер")])

    result = use_case.execute()

    assert result == []
    mock_repo.save.assert_not_called()


def test_stop_words_do_not_affect_other_vacancies(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock
) -> None:
    """Стоп-слово отсеивает только свою вакансию, остальные сохраняются"""
    vacancies = [
        _make_vacancy("1", "Python разработчик"),
        _make_vacancy("2", "DevOps инженер"),
        _make_vacancy("3", "Backend Python"),
    ]
    _setup_source(mock_source_port, vacancies)

    result = use_case.execute()

    assert result == [vacancies[0], vacancies[2]]


@pytest.mark.parametrize("stop_words", [None, []])
def test_no_stop_words_saves_everything(
    mock_source_port: MagicMock, mock_repo: MagicMock, stop_words: list[str] | None
) -> None:
    """Без стоп-слов (None или пустой список) сохраняются все вакансии"""
    use_case = CollectVacanciesUseCase(
        source_port=mock_source_port,
        repository=mock_repo,
        source=SOURCE,
        stop_words=stop_words,
    )
    vacancies = [_make_vacancy("1", "Python QA"), _make_vacancy("2", "DevOps")]
    _setup_source(mock_source_port, vacancies)

    result = use_case.execute()

    assert result == vacancies


def test_fetch_vacancy_returns_none_is_skipped(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """Если fetch_vacancy вернул None, вакансия пропускается, остальные обрабатываются"""
    first, third = _make_vacancy("1"), _make_vacancy("3")
    mock_source_port.fetch_urls.return_value = {
        "1": first.url,
        "2": _url("2"),
        "3": third.url,
    }
    by_id = {"1": first, "2": None, "3": third}
    mock_source_port.fetch_vacancy.side_effect = lambda external_id, url: by_id[external_id]

    result = use_case.execute()

    assert result == [first, third]
    assert mock_repo.save.call_count == 2


def test_save_returns_false_not_in_result(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """Вакансия, для которой save вернул False, не попадает в результат"""
    vacancies = [_make_vacancy("1"), _make_vacancy("2")]
    _setup_source(mock_source_port, vacancies)
    mock_repo.save.side_effect = lambda vacancy: vacancy.external_id == "2"

    result = use_case.execute()

    assert result == [vacancies[1]]


def test_save_called_once_per_new_vacancy(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """save вызывается ровно один раз для каждой новой вакансии с самим объектом"""
    vacancies = [_make_vacancy("1"), _make_vacancy("2")]
    _setup_source(mock_source_port, vacancies)

    use_case.execute()

    assert mock_repo.save.call_args_list == [call(vacancies[0]), call(vacancies[1])]


def test_source_blocked_in_fetch_urls_propagates(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """SourceBlockedError из fetch_urls пробрасывается наверх, ничего не сохраняется"""
    mock_source_port.fetch_urls.side_effect = SourceBlockedError("captcha", 403)

    with pytest.raises(SourceBlockedError):
        use_case.execute()

    mock_repo.save.assert_not_called()


def test_source_blocked_in_fetch_vacancy_propagates(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock
) -> None:
    """SourceBlockedError из fetch_vacancy пробрасывается с сохранением кода ответа"""
    mock_source_port.fetch_urls.return_value = {"1": _url("1")}
    mock_source_port.fetch_vacancy.side_effect = SourceBlockedError("blocked", 429)

    with pytest.raises(SourceBlockedError) as exc_info:
        use_case.execute()

    assert exc_info.value.code_response == 429


def test_source_blocked_keeps_already_saved(
    use_case: CollectVacanciesUseCase, mock_source_port: MagicMock, mock_repo: MagicMock
) -> None:
    """При блокировке на второй вакансии первая уже сохранена, ошибка пробрасывается"""
    first = _make_vacancy("1")
    mock_source_port.fetch_urls.return_value = {"1": first.url, "2": _url("2")}

    def fetch_vacancy(external_id: str, url: str) -> Vacancy:
        if external_id == "2":
            raise SourceBlockedError("blocked", 403)
        return first

    mock_source_port.fetch_vacancy.side_effect = fetch_vacancy

    with pytest.raises(SourceBlockedError):
        use_case.execute()

    mock_repo.save.assert_called_once_with(first)
