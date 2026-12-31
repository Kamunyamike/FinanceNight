"""Historical OHLC CSV loading and validation (standard library only).

Timestamps must be ISO 8601 with an explicit UTC offset ("Z" or "+HH:MM") and are
normalized to UTC. Those without an offset are ambiguous and are rejected.
MT5 exports carry no offset, so load_mt5_bars() requires the source timezone.
"""

from __future__ import annotations

import csv
import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone, tzinfo
from pathlib import Path

PRICE_COLUMNS = ("open", "high", "low", "close")
REQUIRED_COLUMNS = ("timestamp", *PRICE_COLUMNS)
MT5_REQUIRED_COLUMNS = ("<DATE>", "<TIME>", "<OPEN>", "<HIGH>", "<LOW>", "<CLOSE>")
MT5_RENAMES = {
    "<OPEN>": "open",
    "<HIGH>": "high",
    "<LOW>": "low",
    "<CLOSE>": "close",
    "<TICKVOL>": "volume",
}


class DataValidationError(ValueError):
    """The CSV contains invalid data; the message gives the location."""


@dataclass(frozen=True)
class Bar:
    timestamp: datetime  # timezone-aware, UTC
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


def load_bars(path: str | Path) -> list[Bar]:
    """Load bars in chronological order, raising on the first invalid record.

    Nothing is dropped, sorted or filled in. Volume is None where absent or blank.
    Columns other than the required ones and volume are ignored.
    """
    return _read_bars(path, REQUIRED_COLUMNS)


def load_mt5_bars(path: str | Path, *, source_timezone: tzinfo) -> list[Bar]:
    """Load a tab-separated MT5 bar export, validated as in load_bars().

    source_timezone is the timezone the export was written in. Confirm it with the
    broker; there is no default. Volume is MT5 tick volume (<TICKVOL>).
    """
    if not isinstance(source_timezone, tzinfo):
        raise TypeError("source_timezone must be an explicit tzinfo")
    return _read_bars(
        path,
        MT5_REQUIRED_COLUMNS,
        delimiter="\t",
        convert=lambda row: _convert_mt5_row(row, source_timezone),
    )


def _read_bars(
    path: str | Path,
    required: tuple[str, ...],
    delimiter: str = ",",
    convert: Callable[[dict], dict] = lambda row: row,
) -> list[Bar]:
    bars: list[Bar] = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        columns = reader.fieldnames or []
        missing = [c for c in required if c not in columns]
        if missing:
            raise DataValidationError(f"{path}: missing required columns: {', '.join(missing)}")
        if len(set(columns)) != len(columns):
            raise DataValidationError(f"{path}: repeated column names")

        for row in reader:
            try:
                row = convert(row)
                bar = _parse_bar(row)
                if bars and bar.timestamp == bars[-1].timestamp:
                    raise ValueError(f"duplicate timestamp {row['timestamp']!r}")
                if bars and bar.timestamp < bars[-1].timestamp:
                    raise ValueError(f"timestamp {row['timestamp']!r} is out of order")
            except ValueError as e:
                raise DataValidationError(f"{path}, line {reader.line_num}: {e}") from e
            bars.append(bar)
    return bars


def _convert_mt5_row(row: dict, source_timezone: tzinfo) -> dict:
    """Rename MT5 columns and combine date and time into an ISO 8601 timestamp."""
    text = f"{row['<DATE>']} {row['<TIME>']}"
    try:
        value = datetime.strptime(text, "%Y.%m.%d %H:%M:%S")
    except ValueError:
        raise ValueError(f"invalid timestamp {text!r}") from None
    value = value.replace(tzinfo=source_timezone)
    if value.utcoffset() != value.replace(fold=1).utcoffset():
        raise ValueError(f"timestamp {text!r} is ambiguous or nonexistent (clock change)")
    converted = {MT5_RENAMES.get(column, column): v for column, v in row.items()}
    return {**converted, "timestamp": value.isoformat()}


def _parse_bar(row: dict) -> Bar:
    if None in row:  # DictReader collects surplus values under None
        raise ValueError("more values than columns")
    timestamp = _parse_timestamp(row["timestamp"])
    prices = {c: _parse_number(c, row[c]) for c in PRICE_COLUMNS}
    if min(prices.values()) <= 0:
        raise ValueError("prices must be positive")
    if prices["high"] != max(prices.values()) or prices["low"] != min(prices.values()):
        raise ValueError("invalid OHLC: high/low do not bound open and close")

    volume = None
    if (row.get("volume") or "").strip():
        volume = _parse_number("volume", row["volume"])
        if volume < 0:
            raise ValueError("volume must not be negative")
    return Bar(timestamp=timestamp, volume=volume, **prices)


def _parse_timestamp(text: str | None) -> datetime:
    try:
        value = datetime.fromisoformat((text or "").strip())
    except ValueError:
        raise ValueError(f"invalid timestamp {text!r}") from None
    if value.tzinfo is None:
        raise ValueError(f"timestamp {text!r} has no timezone")
    try:
        return value.astimezone(timezone.utc)
    except OverflowError:
        raise ValueError(f"invalid timestamp {text!r}") from None


def _parse_number(column: str, text: str | None) -> float:
    if not (text or "").strip():
        raise ValueError(f"missing {column}")
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise ValueError(f"invalid {column} {text!r}")
    return value
