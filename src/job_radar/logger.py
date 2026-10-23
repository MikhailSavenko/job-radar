import logging
import sys

from pydantic import ValidationError

from job_radar.config import get_settings


def setup_logging() -> None:

    try:
        settings = get_settings()
    except ValidationError as e:
        print(f"CRITICAL: Ошибка конфигурации окружения: {e}", file=sys.stderr)
        sys.exit(1)

    logging.basicConfig(
        level=logging.DEBUG if settings.debug else logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s %(message)s",
        stream=sys.stderr,
        force=True,
    )
