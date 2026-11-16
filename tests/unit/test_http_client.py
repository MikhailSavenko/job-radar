from unittest.mock import MagicMock

import httpx

from job_radar.adapters.http_client import request_page_with_retry


def test_request_page_with_retry_status_ok(mock_client: MagicMock) -> None:

    expected_response = httpx.Response(status_code=200, text="OK")
    mock_client.request.return_value = expected_response

    result = request_page_with_retry(
        client=mock_client, url="https://rabota.by", method="GET"
    )

    assert result == expected_response
    mock_client.request.assert_called_once_with(url="https://rabota.by", method="GET")
