from unittest.mock import MagicMock

import httpx
import pytest

from job_radar.adapters.http_client import request_page_with_retry


def test_request_page_with_retry_status_ok(mock_client: MagicMock) -> None:

    expected_response = httpx.Response(status_code=200, text="OK")
    mock_client.request.return_value = expected_response

    result = request_page_with_retry(
        client=mock_client, url="https://rabota.by", method="GET"
    )

    assert result == expected_response
    mock_client.request.assert_called_once_with(url="https://rabota.by", method="GET")


@pytest.mark.parametrize(
    "first_attempt_outcome",
    [
        pytest.param(httpx.TimeoutException("Timeout"), id="timeout"),
        pytest.param(httpx.TransportError("Transport Error"), id="transport_error"),
        pytest.param(
            httpx.Response(status_code=503, text="Bad Gateway"), id="status_503"
        ),
    ],
)
def test_request_page_with_retry_success_after_error(
    mock_client: MagicMock,
    no_sleep: None,
    first_attempt_outcome: httpx.RequestError | httpx.Response,
) -> None:
    expected_response = httpx.Response(status_code=200, text="OK")
    mock_client.request.side_effect = [first_attempt_outcome, expected_response]

    result = request_page_with_retry(
        client=mock_client, url="https://rabota.by", method="GET", attempts=3
    )
    assert result == expected_response
    assert mock_client.request.call_count == 2


@pytest.mark.parametrize("status_code", [400, 403, 404, 429])
def test_request_page_with_retry_client_error_no_retry(
    mock_client: MagicMock, status_code: int
) -> None:
    expected_response = httpx.Response(status_code=status_code, text="Client Error")
    mock_client.request.return_value = expected_response

    result = request_page_with_retry(
        client=mock_client, url="https://rabota.by", method="GET", attempts=3
    )

    assert result == expected_response
    mock_client.request.assert_called_once()


def test_request_page_with_retry_non_retryable_errors_raise_immediately(
    mock_client: MagicMock,
) -> None:
    mock_client.request.side_effect = httpx.TooManyRedirects("Too many redirect")

    with pytest.raises(httpx.TooManyRedirects):
        request_page_with_retry(
            client=mock_client, url="https://rabota.by", method="GET", attempts=3
        )
    mock_client.request.assert_called_once()


def test_request_page_with_retry_5xx_exhausted_returns_response(
    mock_client: MagicMock, no_sleep: None
) -> None:
    attempts = 3
    response_503 = httpx.Response(status_code=503, text="Service Unavailable")

    mock_client.request.return_value = response_503

    result = request_page_with_retry(
        client=mock_client, url="https://rabota.by", method="GET", attempts=attempts
    )

    assert result == response_503
    assert mock_client.request.call_count == attempts
