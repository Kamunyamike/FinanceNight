from datetime import datetime, timezone

import pytest

from quantlab.data import DataValidationError, load_bars
from quantlab.ticks import Candle, Gap, convert_ticks, main

HEADER = '"Exness","Symbol","Timestamp","Bid","Ask"\n'


def quote(time, bid, ask, symbol="BTCUSD"):
    return f'"exness","{symbol}","2026-01-05 {time}Z",{bid},{ask}\n'


def at(hour, minute):
    return datetime(2026, 1, 5, hour, minute, tzinfo=timezone.utc)


@pytest.fixture
def source(tmp_path):
    def _write(*rows, header=HEADER):
        path = tmp_path / "ticks.csv"
        path.write_text(header + "".join(rows), encoding="utf-8")
        return path

    return _write


def test_ohlc_uses_bid_with_count_and_average_spread(source):
    path = source(
        quote("00:00:01.000", 100, 101),
        quote("00:05:00.000", 104, 107),
        quote("00:06:00.000", 98, 99),
        quote("00:14:00.000", 102, 105),
    )
    assert convert_ticks(path, "BTCUSD").candles == [Candle(at(0, 0), 100, 104, 98, 102, 4, 2.0)]


def test_candle_boundaries(source):
    path = source(
        quote("00:14:59.999", 100, 101),
        quote("00:15:00.000", 200, 201),
        quote("00:29:59.999", 201, 202),
        quote("00:30:00.000", 300, 301),
    )
    result = convert_ticks(path, "BTCUSD")
    assert [(c.timestamp, c.open, c.close) for c in result.candles] == [
        (at(0, 0), 100, 100),
        (at(0, 15), 200, 201),
        (at(0, 30), 300, 300),
    ]
    assert result.gaps == []


def test_gap_reported_without_fabricated_candles(source):
    path = source(quote("00:01:00.000", 100, 101), quote("01:07:00.000", 100, 101))
    result = convert_ticks(path, "BTCUSD")
    assert [c.timestamp for c in result.candles] == [at(0, 0), at(1, 0)]
    assert result.gaps == [Gap(at(0, 15), at(1, 0), 3)]


@pytest.mark.parametrize(
    ("row", "reason"),
    [
        (quote("00:02:00.000", 999, 1000, symbol="USTEC"), "symbol mismatch"),
        (quote("00:00:59.999", 999, 1000), "out of order"),
        (quote("25:00:00.000", 999, 1000), "invalid timestamp"),
        (quote("00:02:00.000", 999, 1000).replace("Z", ""), "invalid timestamp"),
        (quote("00:02:00.000", 999, 998), "invalid price"),
        (quote("00:02:00.000", 0, 1), "invalid price"),
        (quote("00:02:00.000", "", 1000), "invalid price"),
        (quote("00:02:00.000", 999, "nan"), "invalid price"),
        ('"exness","BTCUSD"\n', "wrong number of fields"),
    ],
)
def test_invalid_quote_rejected_and_counted(source, row, reason):
    path = source(quote("00:01:00.000", 100, 101), row, quote("00:03:00.000", 102, 103))
    result = convert_ticks(path, "BTCUSD")
    assert result.rejected == {reason: 1}
    assert result.first_rejected_line == {reason: 3}
    assert result.candles == [Candle(at(0, 0), 100, 102, 100, 102, 2, 1.0)]


def test_repeated_timestamps_accepted_and_counted(source):
    path = source(quote("00:01:00.000", 100, 101), quote("00:01:00.000", 102, 103))
    result = convert_ticks(path, "BTCUSD")
    assert (result.accepted, result.repeated_timestamps) == (2, 1)
    assert result.candles[0].close == 102


def test_wrong_symbol_file_or_header_raises(source):
    with pytest.raises(DataValidationError, match="no valid BTCUSD quotes"):
        convert_ticks(source(quote("00:01:00.000", 100, 101, symbol="USTEC")), "BTCUSD")
    with pytest.raises(DataValidationError, match="expected columns"):
        convert_ticks(source(header="a,b\n"), "BTCUSD")


def test_output_loads_with_existing_loader_and_preserves_source(source, tmp_path):
    path = source(quote("00:01:00.000", 100, 101), quote("01:07:00.000", 100, 101))
    original = path.read_bytes()
    main(str(path), "BTCUSD", str(tmp_path / "out"))
    assert [b.timestamp for b in load_bars(tmp_path / "out" / "BTCUSD_M15.csv")] == [
        at(0, 0),
        at(1, 0),
    ]
    assert len((tmp_path / "out" / "BTCUSD_M15_gaps.csv").read_text().splitlines()) == 2
    assert path.read_bytes() == original
