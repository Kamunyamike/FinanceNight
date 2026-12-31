"""Market configuration loading (standard library only)."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "markets.toml"


@dataclass(frozen=True)
class BrokerSpec:
    """Broker-specific contract details; None means pending confirmation."""

    name: str
    possible_symbols: list[str]
    mt5_symbol: str | None = None
    contract_size: float | None = None
    spread: float | None = None
    leverage: float | None = None
    commission: float | None = None
    swap_long: float | None = None
    swap_short: float | None = None
    trading_sessions: list[str] | None = None


@dataclass(frozen=True)
class Market:
    name: str
    asset_class: str
    instrument: str
    timezone: str
    currency: str
    broker: BrokerSpec


def load_markets(path: str | Path = DEFAULT_CONFIG) -> dict[str, Market]:
    """Load market definitions from a TOML file, keyed by market name."""
    with open(path, "rb") as f:
        data = tomllib.load(f)
    return {
        name: Market(name=name, **{**fields, "broker": BrokerSpec(**fields["broker"])})
        for name, fields in data["markets"].items()
    }
