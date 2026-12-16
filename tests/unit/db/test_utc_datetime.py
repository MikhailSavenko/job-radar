from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy.dialects import sqlite

from job_radar.adapters.db.models import UTCDateTime

MINSK = timezone(timedelta(hours=3))
DIALECT = sqlite.dialect()


@pytest.fixture
def type_() -> UTCDateTime:
    return UTCDateTime()


def test_bind_none_returns_none(type_: UTCDateTime) -> None:
    """None при записи остаётся None"""
    assert type_.process_bind_param(None, DIALECT) is None


def test_bind_converts_aware_datetime_to_utc(type_: UTCDateTime) -> None:
    """Aware-время с другой таймзоной при записи приводится к UTC"""
    value = datetime(2026, 1, 1, 12, 0, tzinfo=MINSK)

    result = type_.process_bind_param(value, DIALECT)

    assert result == datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
    assert result is not None
    assert result.utcoffset() == timedelta(0)


def test_bind_naive_datetime_raises(type_: UTCDateTime) -> None:
    """Naive-время при записи запрещено"""
    with pytest.raises(ValueError, match="timezone"):
        type_.process_bind_param(datetime(2026, 1, 1, 12, 0), DIALECT)


def test_result_none_returns_none(type_: UTCDateTime) -> None:
    """None при чтении остаётся None"""
    assert type_.process_result_value(None, DIALECT) is None


def test_result_naive_datetime_gets_utc(type_: UTCDateTime) -> None:
    """Naive-время из SQLite трактуется как UTC без сдвига значения"""
    result = type_.process_result_value(datetime(2026, 1, 1, 9, 0), DIALECT)

    assert result == datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
    assert result is not None
    assert result.tzinfo == UTC


def test_result_aware_datetime_converted_to_utc(type_: UTCDateTime) -> None:
    """Aware-время при чтении приводится к UTC"""
    result = type_.process_result_value(datetime(2026, 1, 1, 12, 0, tzinfo=MINSK), DIALECT)

    assert result is not None
    assert result.tzinfo == UTC
    assert result.hour == 9
