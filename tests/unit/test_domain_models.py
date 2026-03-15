from __future__ import annotations

from datetime import timezone
from decimal import Decimal

import pytest

from perpdex.domain.funding import annualize_hourly_funding_rate, normalize_funding_rate
from perpdex.domain.models import (
    Exchange,
    FundingSnapshot,
    IngestionHealthEvent,
    Instrument,
    utcnow,
)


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
    assert snapshot.funding_rate_raw == Decimal("0.1")
    assert snapshot.funding_interval_hours == 1
    assert snapshot.funding_interval_seconds == 3600
    assert event.ts.tzinfo == timezone.utc


def test__normalize_funding_rate__converts_to_hourly_rate():
    assert normalize_funding_rate(Decimal("0.016"), 8 * 3600) == Decimal("0.002")


def test__annualize_hourly_funding_rate__compounds_over_year():
    assert annualize_hourly_funding_rate(Decimal("0.001")) > Decimal("0.001")


def test__funding_snapshot__rejects_non_positive_intervals():
    with pytest.raises(ValueError, match="funding_interval_hours"):
        FundingSnapshot(
            exchange="hyperliquid",
            symbol="BTC",
            funding_rate=Decimal("0.1"),
            funding_interval_hours=0,
        )


def test__funding_snapshot__rejects_non_positive_interval_seconds():
    with pytest.raises(ValueError, match="funding_interval_seconds"):
        FundingSnapshot(
            exchange="hyperliquid",
            symbol="BTC",
            funding_rate=Decimal("0.1"),
            funding_interval_seconds=0,
        )
