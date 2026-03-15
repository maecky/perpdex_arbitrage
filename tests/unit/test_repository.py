from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from perpdex.db.repository import Repository
from perpdex.domain.models import FundingSnapshot, IngestionHealthEvent, Instrument
from tests.conftest import FakeAsyncSession, FakeExecuteResult


@pytest.mark.asyncio
async def test__upsert_instruments__returns_without_query_for_empty_input():
    session = FakeAsyncSession()
    repo = Repository(session)

    await repo.upsert_instruments([])

    assert session.calls == []


@pytest.mark.asyncio
async def test__insert_funding_snapshots__serializes_payload_and_maps_fields():
    session = FakeAsyncSession()
    repo = Repository(session)
    snapshot = FundingSnapshot(
        exchange="hyperliquid",
        symbol="BTC",
        funding_rate=Decimal("0.001"),
        funding_time=datetime(2024, 1, 1, tzinfo=timezone.utc),
        mark_price=Decimal("100"),
        index_price=Decimal("99"),
        open_interest=Decimal("12"),
        raw_payload={"side": "buy"},
    )

    await repo.insert_funding_snapshots([snapshot])

    assert len(session.calls) == 1
    call = session.calls[0]
    assert "INSERT INTO funding_snapshots" in call.query
    assert call.params == [
        {
            "ts": snapshot.ts,
            "exchange_code": "hyperliquid",
            "symbol": "BTC",
            "funding_rate": Decimal("0.001"),
            "funding_rate_raw": Decimal("0.001"),
            "funding_interval_hours": 1,
            "funding_interval_seconds": 3600,
            "funding_time": datetime(2024, 1, 1, tzinfo=timezone.utc),
            "mark_price": Decimal("100"),
            "index_price": Decimal("99"),
            "open_interest": Decimal("12"),
            "raw_payload": json.dumps({"side": "buy"}),
        }
    ]


@pytest.mark.asyncio
async def test__insert_health_events__maps_event_fields():
    event = IngestionHealthEvent(
        exchange="nado",
        channel="funding",
        status="error",
        latency_ms=55,
        message="boom",
    )
    session = FakeAsyncSession()
    repo = Repository(session)

    await repo.insert_health_events([event])

    assert len(session.calls) == 1
    assert session.calls[0].params == [
        {
            "ts": event.ts,
            "exchange_code": "nado",
            "channel": "funding",
            "status": "error",
            "latency_ms": 55,
            "message": "boom",
            "raw_payload": None,
        }
    ]


@pytest.mark.asyncio
async def test__insert_funding_snapshots__returns_without_query_for_empty_input():
    session = FakeAsyncSession()
    repo = Repository(session)

    await repo.insert_funding_snapshots([])

    assert session.calls == []


@pytest.mark.asyncio
async def test__insert_health_events__returns_without_query_for_empty_input():
    session = FakeAsyncSession()
    repo = Repository(session)

    await repo.insert_health_events([])

    assert session.calls == []


@pytest.mark.asyncio
async def test__list_exchanges__returns_mapping_rows_as_dicts():
    rows = [{"code": "hyperliquid", "name": "Hyperliquid"}]
    session = FakeAsyncSession(results=[FakeExecuteResult(rows=rows)])
    repo = Repository(session)

    result = await repo.list_exchanges()

    assert result == rows
    assert "ORDER BY code" in session.calls[0].query


@pytest.mark.asyncio
async def test__list_instruments__adds_exchange_filter_when_present():
    rows = [{"exchange_code": "hyperliquid", "external_symbol": "BTC"}]
    session = FakeAsyncSession(results=[FakeExecuteResult(rows=rows)])
    repo = Repository(session)

    result = await repo.list_instruments(exchange="hyperliquid")

    assert result == rows
    assert "WHERE exchange_code = :exchange" in session.calls[0].query
    assert session.calls[0].params == {"exchange": "hyperliquid"}


@pytest.mark.asyncio
async def test__list_instruments__lists_all_when_exchange_missing():
    rows = [{"exchange_code": "hyperliquid", "external_symbol": "BTC"}]
    session = FakeAsyncSession(results=[FakeExecuteResult(rows=rows)])
    repo = Repository(session)

    result = await repo.list_instruments()

    assert result == rows
    assert "ORDER BY exchange_code, external_symbol" in session.calls[0].query
    assert session.calls[0].params is None


@pytest.mark.asyncio
async def test__funding_latest__builds_query_with_optional_filters():
    rows = [{"exchange_code": "hyperliquid", "symbol": "BTC"}]
    session = FakeAsyncSession(results=[FakeExecuteResult(rows=rows)])
    repo = Repository(session)

    result = await repo.funding_latest(exchange="hyperliquid", symbol="BTC")

    assert result == rows
    assert "WHERE exchange_code = :exchange AND symbol = :symbol" in session.calls[0].query
    assert session.calls[0].params == {"exchange": "hyperliquid", "symbol": "BTC"}


@pytest.mark.asyncio
async def test__funding_history__uses_limit_and_exchange_filter():
    rows = [{"exchange_code": "hyperliquid", "symbol": "BTC"}]
    session = FakeAsyncSession(results=[FakeExecuteResult(rows=rows)])
    repo = Repository(session)

    result = await repo.funding_history(symbol="BTC", exchange="hyperliquid", limit=25)

    assert result == rows
    assert "AND exchange_code = :exchange" in session.calls[0].query
    assert session.calls[0].params == {"symbol": "BTC", "limit": 25, "exchange": "hyperliquid"}


@pytest.mark.asyncio
async def test__funding_latest__selects_normalized_rate_columns():
    session = FakeAsyncSession(results=[FakeExecuteResult(rows=[])])
    repo = Repository(session)

    await repo.funding_latest()

    assert "funding_rate_raw" in session.calls[0].query
    assert "funding_interval_hours" in session.calls[0].query
    assert "funding_interval_seconds" in session.calls[0].query


@pytest.mark.asyncio
async def test__upsert_instruments__sends_all_dataclass_fields():
    instrument = Instrument(
        exchange="hyperliquid",
        external_symbol="BTC-PERP",
        normalized_symbol="BTC",
        base_asset="BTC",
        quote_asset="USD",
        category="perp",
        is_tradfi=False,
        active=True,
    )
    session = FakeAsyncSession()
    repo = Repository(session)

    await repo.upsert_instruments([instrument])

    assert len(session.calls) == 1
    assert session.calls[0].params == [
        {
            "exchange": "hyperliquid",
            "external_symbol": "BTC-PERP",
            "normalized_symbol": "BTC",
            "base_asset": "BTC",
            "quote_asset": "USD",
            "category": "perp",
            "is_tradfi": False,
            "active": True,
        }
    ]
