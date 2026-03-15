from __future__ import annotations

import pytest

from perpdex.adapters.edgex import EdgeXAdapter
from perpdex.adapters.extended import ExtendedAdapter
from perpdex.adapters.hyperliquid import HyperliquidAdapter
from perpdex.adapters.nado import NadoAdapter
from perpdex.adapters.paradex import ParadexAdapter
from perpdex.adapters.registry import get_exchange_adapter, get_exchange_adapters
from perpdex.adapters.variational import VariationalAdapter


@pytest.mark.parametrize(
    ("exchange", "expected_type"),
    [
        (" hyperliquid ", HyperliquidAdapter),
        ("EXTENDED", ExtendedAdapter),
        ("paradex", ParadexAdapter),
        ("edgex", EdgeXAdapter),
        ("nado", NadoAdapter),
        ("variational", VariationalAdapter),
    ],
)
def test__get_exchange_adapter__returns_expected_adapter(exchange, expected_type):
    adapter = get_exchange_adapter(exchange)

    assert isinstance(adapter, expected_type)


def test__get_exchange_adapter__raises_for_unsupported_exchange():
    with pytest.raises(ValueError, match="Unsupported exchange: unknown"):
        get_exchange_adapter("unknown")


def test__get_exchange_adapters__preserves_input_order():
    adapters = get_exchange_adapters(["nado", "hyperliquid", "paradex"])

    assert [adapter.name for adapter in adapters] == ["nado", "hyperliquid", "paradex"]
