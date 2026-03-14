from __future__ import annotations

from perpdex.adapters.base import ExchangeAdapter
from perpdex.adapters.edgex import EdgeXAdapter
from perpdex.adapters.extended import ExtendedAdapter
from perpdex.adapters.hyperliquid import HyperliquidAdapter
from perpdex.adapters.nado import NadoAdapter
from perpdex.adapters.paradex import ParadexAdapter
from perpdex.adapters.variational import VariationalAdapter


def get_exchange_adapter(exchange: str) -> ExchangeAdapter:
    normalized = exchange.strip().lower()
    if normalized == "hyperliquid":
        return HyperliquidAdapter()
    if normalized == "extended":
        return ExtendedAdapter()
    if normalized == "paradex":
        return ParadexAdapter()
    if normalized == "edgex":
        return EdgeXAdapter()
    if normalized == "nado":
        return NadoAdapter()
    if normalized == "variational":
        return VariationalAdapter()

    raise ValueError(f"Unsupported exchange: {exchange}")


def get_exchange_adapters(exchanges: list[str]) -> list[ExchangeAdapter]:
    return [get_exchange_adapter(exchange) for exchange in exchanges]
