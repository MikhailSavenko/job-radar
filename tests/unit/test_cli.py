from typer.testing import CliRunner

from job_radar.interfaces.cli import app

runner = CliRunner()


def test_cli_ping_command_returns_success() -> None:
    """Тестируем, что команда 'job-radar ping' возвращает успех и правильный текст."""
    result = runner.invoke(app, ["ping"])

    assert result.exit_code == 0
    assert "pong!" in result.stdout


def test_cli_version_command_returns_success() -> None:
    """Тестируем, что команда 'job-radar version'
    возвращает успех и правильный текст."""
    result = runner.invoke(app, ["version"])

    assert result.exit_code == 0
    assert "CLI Version" in result.stdout
