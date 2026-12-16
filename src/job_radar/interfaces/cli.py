import importlib.metadata

import typer

from job_radar.config import get_settings
from job_radar.logger import setup_logging

app = typer.Typer(help="Инструменты управления для Job Radar CLI")


@app.callback()
def main() -> None:
    """Инициализировать логирование перед выполнением любой команды."""
    setup_logging()


@app.command()
def version() -> None:
    """Вывести текущую версию и название приложения."""
    settings = get_settings()

    try:
        current_version = importlib.metadata.version("job-radar")
    except importlib.metadata.PackageNotFoundError:
        current_version = "0.1.0-dev"

    typer.echo(f"{settings.app_name} CLI Version: {current_version}")


@app.command()
def ping() -> None:
    """Проверить доступность приложения(эхо-команда)."""
    typer.echo("pong! Приложение работает и откликается.")


@app.command()
def fetch_urls_rabota_by_command() -> None:
    """Временная комманда для проверки работы fetch_urls"""
    from job_radar.adapters.http_client import create_scrapper_client
    from job_radar.adapters.sources.rabota_by import RabotaBySource

    with create_scrapper_client() as client:
        rabota = RabotaBySource(
            client=client,
            search_queries=[
                "area=16&search_field=name&text=python&experience=noExperience&experience=between1And3"
            ],
        )

        print(rabota.fetch_urls())


@app.command("collect")
def collect_vacancies() -> None:
    from job_radar.adapters.db.sqlite_vacancy_repository import (
        SqliteVacancyRepository,
        create_session_factory,
    )
    from job_radar.adapters.http_client import create_scrapper_client
    from job_radar.adapters.sources.rabota_by import RabotaBySource
    from job_radar.domain.vacancy import VacancySource
    from job_radar.use_cases.collect_vacancies import CollectVacanciesUseCase

    settings = get_settings()
    session_factory = create_session_factory(settings.database_url)
    sqlite_repo = SqliteVacancyRepository(session_factory=session_factory)

    with create_scrapper_client() as client:
        rabota = RabotaBySource(client=client, search_queries=settings.search_queries)
        use_case = CollectVacanciesUseCase(rabota, sqlite_repo, VacancySource.RABOTA_BY)
        use_case.execute()


if __name__ == "__main__":
    app()
