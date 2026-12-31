from datetime import datetime, timedelta, timezone, tzinfo

import pytest

from quantlab.data import Bar, DataValidationError, load_bars, load_mt5_bars

HEADER = "timestamp,open,high,low,close,volume\n"
ROW_1 = "2024-01-02T00:00:00Z,100,110,90,105,7\n"
ROW_2 = "2024-01-02T00:01:00Z,105,106,104,104.5,\n"


@pytest.fixture
def load(tmp_path):
    def _load(text):
        path = tmp_path / "bars.csv"
        path.write_text(text, encoding="utf-8")
        return load_bars(path)

    return _load


def test_valid_csv(load):
    assert load(HEADER + ROW_1 + ROW_2) == [
        Bar(datetime(2024, 1, 2, 0, 0, tzinfo=timezone.utc), 100, 110, 90, 105, 7),
        Bar(datetime(2024, 1, 2, 0, 1, tzinfo=timezone.utc), 105, 106, 104, 104.5, None),
    ]


def test_volume_column_is_optional(load):
    bars = load("timestamp,open,high,low,close\n2024-01-02T00:00:00Z,100,110,90,105\n")
    assert bars[0].volume is None


@pytest.mark.parametrize(
    "text",
    [
        "2024-01-02T00:00:00Z",
        "2024-01-02T00:00:00+00:00",
        "2024-01-02T03:00:00+03:00",
        "2024-01-01T19:00:00-05:00",
    ],
)
def test_timestamp_normalized_to_utc(load, text):
    timestamp = load(HEADER + f"{text},100,110,90,105,7\n")[0].timestamp
    assert timestamp == datetime(2024, 1, 2, tzinfo=timezone.utc)
    assert timestamp.tzinfo is timezone.utc


@pytest.mark.parametrize("column", ["timestamp", "open", "high", "low", "close"])
def test_missing_column_rejected(load, column):
    with pytest.raises(DataValidationError, match=f"missing required columns: {column}"):
        load(HEADER.replace(column, "other") + ROW_1)


def test_empty_file_rejected(load):
    with pytest.raises(DataValidationError, match="missing required columns"):
        load("")


@pytest.mark.parametrize(
    ("row", "message"),
    [
        ("not-a-date,100,110,90,105,7", "invalid timestamp"),
        (",100,110,90,105,7", "invalid timestamp"),
        ("2024-01-02T00:01:00,100,110,90,105,7", "has no timezone"),
        ("2024-01-02,100,110,90,105,7", "has no timezone"),
        ("0001-01-01T00:00:00+03:00,100,110,90,105,7", "invalid timestamp"),
        ("2024-01-02T00:00:00Z,100,110,90,105,7", "duplicate timestamp"),
        ("2024-01-02T03:00:00+03:00,100,110,90,105,7", "duplicate timestamp"),
        ("2024-01-01T23:59:00Z,100,110,90,105,7", "out of order"),
        ("2024-01-02T00:01:00Z,,110,90,105,7", "missing open"),
        ("2024-01-02T00:01:00Z,100,,90,105,7", "missing high"),
        ("2024-01-02T00:01:00Z,100,110,,105,7", "missing low"),
        ("2024-01-02T00:01:00Z,100,110,90,,7", "missing close"),
        ("2024-01-02T00:01:00Z,100,110", "missing low"),
        ("2024-01-02T00:01:00Z,nan,110,90,105,7", "invalid open"),
        ("2024-01-02T00:01:00Z,abc,110,90,105,7", "invalid open"),
        ("2024-01-02T00:01:00Z,0,110,0,105,7", "must be positive"),
        ("2024-01-02T00:01:00Z,100,104,90,105,7", "invalid OHLC"),
        ("2024-01-02T00:01:00Z,100,110,101,105,7", "invalid OHLC"),
        ("2024-01-02T00:01:00Z,100,90,110,105,7", "invalid OHLC"),
        ("2024-01-02T00:01:00Z,100,110,90,105,-1", "volume must not be negative"),
        ("2024-01-02T00:01:00Z,100,110,90,105,7,8", "more values than columns"),
    ],
)
def test_invalid_record_rejected_with_line_number(load, row, message):
    with pytest.raises(DataValidationError, match=f"line 3: .*{message}"):
        load(HEADER + ROW_1 + row + "\n")


MT5_HEADER = "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n"
MT5_ROW = "2024.01.02\t03:00:00\t100\t110\t90\t105\t7\t0\t12\n"
# Synthetic offset for testing only; not a statement about the Exness server timezone.
PLUS_3 = timezone(timedelta(hours=3))


class ClockChange(tzinfo):
    """Offset depends on fold, as during a repeated or skipped local hour."""

    def utcoffset(self, dt):
        return timedelta(hours=2 if dt.fold else 3)


@pytest.fixture
def load_mt5(tmp_path):
    def _load(text, **kwargs):
        path = tmp_path / "mt5.csv"
        path.write_text(text, encoding="utf-8")
        return load_mt5_bars(path, **kwargs)

    return _load


def test_mt5_converted_to_utc(load_mt5):
    bars = load_mt5(MT5_HEADER + MT5_ROW, source_timezone=PLUS_3)
    assert bars == [Bar(datetime(2024, 1, 2, tzinfo=timezone.utc), 100, 110, 90, 105, 7)]
    assert bars[0].timestamp.tzinfo is timezone.utc


@pytest.mark.parametrize("kwargs", [{}, {"source_timezone": None}, {"source_timezone": "UTC"}])
def test_mt5_requires_source_timezone(load_mt5, kwargs):
    with pytest.raises(TypeError, match="source_timezone"):
        load_mt5(MT5_HEADER + MT5_ROW, **kwargs)


def test_mt5_missing_column_rejected(load_mt5):
    with pytest.raises(DataValidationError, match="missing required columns: <TIME>"):
        load_mt5(MT5_HEADER.replace("<TIME>", "<OTHER>") + MT5_ROW, source_timezone=PLUS_3)


@pytest.mark.parametrize(
    ("row", "message"),
    [
        ("2024.13.02\t03:01:00\t100\t110\t90\t105\t7", "invalid timestamp"),
        ("2024.01.02\t\t100\t110\t90\t105\t7", "invalid timestamp"),
        ("2024.01.02\t03:00:00\t100\t110\t90\t105\t7", "duplicate timestamp"),
        ("2024.01.02\t02:59:00\t100\t110\t90\t105\t7", "out of order"),
        ("2024.01.02\t03:01:00\t100\t104\t90\t105\t7", "invalid OHLC"),
    ],
)
def test_mt5_invalid_record_rejected(load_mt5, row, message):
    with pytest.raises(DataValidationError, match=f"line 3: .*{message}"):
        load_mt5(MT5_HEADER + MT5_ROW + row + "\n", source_timezone=PLUS_3)


def test_mt5_clock_change_rejected(load_mt5):
    with pytest.raises(DataValidationError, match="ambiguous or nonexistent"):
        load_mt5(MT5_HEADER + MT5_ROW, source_timezone=ClockChange())
