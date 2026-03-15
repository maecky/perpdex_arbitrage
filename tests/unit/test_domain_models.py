from __future__ import annotations

from datetime import timezone
from decimal import Decimal

from perpdex.domain.models import Exchange, FundingSnapshot, IngestionHealthEvent, Instrument, utcnow


def test__utcnow__returns_timezone_aware_datetime():
    now = utcnow()

    assert now.tzinfo == timezone.utc


def test__dataclasses__provide_expected_defaults():
    exchange = Exchange(code="hyperliquid", name="Hyperliquid")
    instrument = Instrument(
        exchange="hyperliquid",
        external_symbol="BTC-PERP",
        normalized_symbol="BTC",
    )
    snapshot = FundingSnapshot(exchange="hyperliquid", symbol="BTC", funding_rate=Decimal("0.1"))
    event = IngestionHealthEvent(exchange="hyperliquid", channel="funding", status="ok")

    assert exchange.venue_type == "dex"
    assert exchange.active is True
    assert instrument.quote_asset is None
    assert instrument.is_tradfi is False
    assert snapshot.ts.tzinfo == timezone.utc
    assert event.ts.tzinfo == timezone.utc
