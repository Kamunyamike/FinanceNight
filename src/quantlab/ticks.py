"""Stream Exness bid/ask tick quotes into UTC-aligned M15 bid candles.

Usage: python -m quantlab.ticks SOURCE_CSV SYMBOL OUTPUT_DIR

Invalid quotes are skipped and counted by reason, never repaired. Intervals with no
valid quotes produce no candle and are reported as gaps; whether a gap is a market
closure or missing data is not inferred. The source file is only read.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from dataclasses import astuple, dataclass, field, fields
from datetime import datetime, timedelta
from pathlib import Path

from quantlab.data import DataValidationError, _parse_number, _parse_timestamp

INTERVAL = timedelta(minutes=15)
COLUMNS = ["Exness", "Symbol", "Timestamp", "Bid", "Ask"]


@dataclass
class Candle:
    timestamp: datetime  # interval start, UTC
    open: float
    high: float
    low: float
    close: float
    quote_count: int
    avg_spread: float  # mean of ask - bid, in price units


@dataclass
class Gap:
    start: datetime  # first missing interval
    end: datetime  # start of the next candle
    missing_candles: int


@dataclass
class Conversion:
    candles: list[Candle] = field(default_factory=list)
    gaps: list[Gap] = field(default_factory=list)
    accepted: int = 0
    repeated_timestamps: int = 0  # accepted: several quotes can share a millisecond
    rejected: Counter[str] = field(default_factory=Counter)
    first_rejected_line: dict[str, int] = field(default_factory=dict)


def convert_ticks(path: str | Path, symbol: str) -> Conversion:
    """Aggregate one symbol's quotes, holding only the candles in memory."""
    result = Conversion()
    candle: Candle | None = None
    last: datetime | None = None
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        if next(reader, None) != COLUMNS:
            raise DataValidationError(f"{path}: expected columns {', '.join(COLUMNS)}")
        for row in reader:
            reason, timestamp, bid, ask = _check_quote(row, symbol, last)
            if reason:
                result.rejected[reason] += 1
                result.first_rejected_line.setdefault(reason, reader.line_num)
                continue
            result.accepted += 1
            result.repeated_timestamps += timestamp == last
            last = timestamp

            if candle is None or timestamp >= candle.timestamp + INTERVAL:
                start = timestamp.replace(
                    minute=timestamp.minute // 15 * 15, second=0, microsecond=0
                )
                if candle is not None and start > candle.timestamp + INTERVAL:
                    expected = candle.timestamp + INTERVAL
                    result.gaps.append(Gap(expected, start, (start - expected) // INTERVAL))
                candle = Candle(start, bid, bid, bid, bid, 0, 0.0)
                result.candles.append(candle)
            candle.high = max(candle.high, bid)
            candle.low = min(candle.low, bid)
            candle.close = bid
            candle.quote_count += 1
            candle.avg_spread += ask - bid  # running total, averaged below
    if not result.candles:
        raise DataValidationError(f"{path}: no valid {symbol} quotes; {dict(result.rejected)}")
    for candle in result.candles:
        candle.avg_spread = round(candle.avg_spread / candle.quote_count, 6)
    return result


def _check_quote(row: list[str], symbol: str, last: datetime | None):
    """Return (rejection reason or None, timestamp, bid, ask)."""
    if len(row) != len(COLUMNS):
        return "wrong number of fields", None, None, None
    if row[1] != symbol:
        return "symbol mismatch", None, None, None
    try:
        timestamp = _parse_timestamp(row[2])
    except ValueError:
        return "invalid timestamp", None, None, None
    try:
        bid, ask = _parse_number("bid", row[3]), _parse_number("ask", row[4])
    except ValueError:
        return "invalid price", None, None, None
    if bid <= 0 or ask < bid:
        return "invalid price", None, None, None
    if last is not None and timestamp < last:
        return "out of order", None, None, None
    return None, timestamp, bid, ask


def write_csv(path: Path, record_type: type, records: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(column.name for column in fields(record_type))
        for record in records:
            writer.writerow(
                v.isoformat() if isinstance(v, datetime) else v for v in astuple(record)
            )


def main(source: str, symbol: str, output_dir: str) -> None:
    result = convert_ticks(source, symbol)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / f"{symbol}_M15.csv", Candle, result.candles)
    write_csv(out / f"{symbol}_M15_gaps.csv", Gap, result.gaps)
    print(f"{symbol}: {len(result.candles)} candles from {result.accepted} quotes")
    print(f"  first/last candle: {result.candles[0].timestamp} / {result.candles[-1].timestamp}")
    print(f"  gaps: {len(result.gaps)} ({sum(g.missing_candles for g in result.gaps)} candles)")
    print(f"  repeated timestamps (accepted): {result.repeated_timestamps}")
    print(f"  rejected: {dict(result.rejected)}, first lines: {result.first_rejected_line}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
