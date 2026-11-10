import random
import time
from typing import Any

import httpx

from job_radar.config import get_settings


def request_page_with_retry(
    client: httpx.Client, url: str, method: str, attempts: int = 3, **kw: Any
) -> httpx.Response:
    """Выполняет HTTP-запрос с экспоненциальной задержкой
    при сетевых сбоях и ошибках 5xx.

    Args:
        client: Экземпляр HTTP-клиента httpx.
        url: Целевой URL-адрес для запроса.
        method: HTTP-метод (например, 'GET', 'POST').
        attempts: Максимальное количество попыток выполнения запроса.
        **kw: Дополнительные именованные аргументы для передачи в client.request.

    Returns:
        httpx.Response: Объект HTTP-ответа.

    Raises:
        httpx.TimeoutException: При исчерпании попыток из-за таймаута сети.
        httpx.TransportError: При исчерпании попыток из-за транспортных ошибок связи.
    """
    for attempt in range(1, attempts + 1):
        try:
            response = client.request(method=method, url=url, **kw)
        except httpx.RequestError as e:
            if not isinstance(e, (httpx.TimeoutException, httpx.TransportError)):
                raise

            if attempt == attempts:
                raise

            time.sleep(min(30.0, 2 ** (attempt - 1)) * (0.5 + random.random()))
            continue

        if response.status_code >= 500:
            if attempt == attempts:
                return response

            time.sleep(min(30.0, 2 ** (attempt - 1)) * (0.5 + random.random()))
            continue

        return response

    raise httpx.ConnectError("Не удалось получить ответ от страницы")


def create_scrapper_client(timeout_seconds: int | float = 10.0) -> httpx.Client:
    """Фабрика для создания и настройки HTTP-клиента под парсинг.

    Задает дефолтные заголовки из .env, чтобы прикидываться браузером (User-Agent),
    и выставляет безопасные таймауты.
    """
    settings = get_settings()

    headers = {
        "User-Agent": settings.user_agent,
        "Accept": settings.accept,
        "Accept-Language": settings.accept_language,
    }

    client = httpx.Client(
        timeout=timeout_seconds, headers=headers, follow_redirects=True
    )

    return client
