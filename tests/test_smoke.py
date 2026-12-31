import quantlab
from quantlab import load_markets
from quantlab.config import DEFAULT_CONFIG


def test_package_imports():
    assert quantlab.__version__


def test_markets_config_loads():
    markets = load_markets()
    assert set(markets) == {"NAS100", "BTCUSD"}
    assert markets["BTCUSD"].instrument == "BTCUSD"
    assert markets["NAS100"].instrument == "NAS100"
    assert all(m.broker.name == "Exness" for m in markets.values())
    assert "US100" in markets["NAS100"].broker.possible_symbols


def test_markets_are_independent(tmp_path):
    text = DEFAULT_CONFIG.read_text(encoding="utf-8")
    header = "[markets.NAS100.broker]\n"
    assert header in text
    path = tmp_path / "markets.toml"
    path.write_text(text.replace(header, header + 'mt5_symbol = "US100"\n'), encoding="utf-8")

    before, after = load_markets(), load_markets(path)
    assert after["NAS100"].broker.mt5_symbol == "US100"
    assert after["BTCUSD"] == before["BTCUSD"]
