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

    client = httpx.Client(timeout=timeout_seconds, headers=headers, follow_redirects=True)

    return client


RETRIABLE = {408, 409, 425, 429, 500, 502, 503, 504}


def should_retry(status: int) -> bool:
    return status in RETRIABLE or status >= 500


def request_with_retry(
    client: httpx.Client, method: str, url: str, attempts: int = 5, **kw: Any
) -> httpx.Response:
    """Выполняет HTTP-запрос с повторными попытками при временных сбоях.

    Повторяет запрос при сетевых ошибках, таймаутах и повторяемых HTTP-статусах
    с экспоненциальной задержкой и джиттером. Учитывает заголовок `Retry-After`.

    Args:
        client: Экземпляр синхронного HTTP-клиента `httpx.Client`.
        method: HTTP-метод запроса (например, `"GET"` или `"POST"`).
        url: URL или относительный путь запроса.
        attempts: Максимальное количество попыток выполнения запроса.
        **kw: Дополнительные именованные аргументы, передаваемые в `client.request`.

    Returns:
        Объект ответа `httpx.Response` после успешного запроса, неповторяемой
        ошибки или исчерпания всех попыток.

    Raises:
        httpx.TimeoutException: Если превышен таймаут на всех попытках.
        httpx.TransportError: Если произошла сетевая ошибка на всех попытках.
        RuntimeError: Если цикл попыток завершился без возврата результата.
    """
    for attempt in range(1, attempts + 1):
        try:
            r = client.request(method, url, **kw)
        except (httpx.TimeoutException, httpx.TransportError):
            if attempt == attempts:
                raise
            time.sleep(min(30.0, 2 ** (attempt - 1)) * (0.5 + random.random()))
            continue

        if r.status_code < 400 or not should_retry(r.status_code):
            return r
        if attempt == attempts:
            return r

        retry_after = r.headers.get("Retry-After")
        delay = (
            float(retry_after)
            if retry_after and retry_after.isdigit()
            else min(30.0, 2 ** (attempt - 1))
        )
        time.sleep(delay * (0.5 + random.random()))
    raise RuntimeError("недостижимая ветка")


def create_llm_client(
    timeout_read: int | float = 120.0, timeout_connect: int | float = 10.0
) -> httpx.Client:
    """Создаёт и настраивает HTTP-клиент для запросов к API LLM.

    Args:
        timeout_read: Таймаут ожидания ответа от сервера в секундах.
        timeout_connect: Таймаут установки соединения в секундах.

    Returns:
        Настроенный экземпляр `httpx.Client` с базовым URL и заголовками авторизации.
    """
    settings = get_settings()

    headers = {
        "Authorization": f"Bearer {settings.llm_api_key.get_secret_value()}",
        "Content-Type": "application/json",
        "X-Title": "job-radar",
    }

    return httpx.Client(
        base_url=settings.llm_base_url,
        headers=headers,
        timeout=httpx.Timeout(timeout_connect, read=timeout_read),
    )
