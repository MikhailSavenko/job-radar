import typer

from job_radar.config import get_settings

app = typer.Typer(help="Инструменты управления для Job Radar CLI")


@app.command()
def version() -> None:
    """Вывести текущую версию и название приложения."""
    settings = get_settings()
    typer.echo(f"{settings.app_name} CLI Version: 0.1.0")


@app.command()
def ping() -> None:
    """Проверить доступность приложения(эхо-команда)."""
    typer.echo("pong! Приложение работает и откликается.")


if __name__ == "__main__":
    app()
