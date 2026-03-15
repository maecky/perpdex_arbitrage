from __future__ import annotations

import pytest

from perpdex.db.repository import Repository


@pytest.mark.asyncio
async def test__repository__persists_and_returns_exchange_instrument_and_funding_rows(
    seeded_market_data,
):
    repo = Repository(seeded_market_data)

    exchanges = await repo.list_exchanges()
    instruments = await repo.list_instruments(exchange="hyperliquid")
    latest = await repo.funding_latest(exchange="hyperliquid", symbol="BTC")
    history = await repo.funding_history(symbol="BTC", exchange="hyperliquid", limit=10)

    assert [row["code"] for row in exchanges] == ["hyperliquid", "nado"]
    assert [row["external_symbol"] for row in instruments] == ["BTC-PERP"]
    assert len(latest) == 1
    assert str(latest[0]["funding_rate"]) == "0.002000000000000000"
    assert str(latest[0]["funding_rate_raw"]) == "0.002000000000000000"
    assert latest[0]["funding_interval_hours"] == 1
    assert latest[0]["funding_interval_seconds"] == 3600
    assert [str(row["funding_rate"]) for row in history] == [
        "0.002000000000000000",
        "0.001000000000000000",
    ]
