from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from perpdex.domain.models import FundingSnapshot, Instrument
from perpdex.ingestion import service as service_module
from perpdex.ingestion.service import IngestionService


class FakeAdapter:
    def __init__(
        self,
        name: str,
        instruments: list[Instrument] | None = None,
        snapshots: list[FundingSnapshot] | None = None,
        fail_on_instruments: bool = False,
    ):
        self.name = name
        self._instruments = list(instruments or [])
        self._snapshots = list(snapshots or [])
        self._fail_on_instruments = fail_on_instruments
        self.fetch_instruments_calls = 0
        self.fetch_funding_rates_calls: list[list[Instrument]] = []

    async def fetch_instruments(self) -> list[Instrument]:
        self.fetch_instruments_calls += 1
        if self._fail_on_instruments:
            raise RuntimeError("instrument fetch failed")
        return list(self._instruments)

    async def fetch_funding_rates(self, instruments: list[Instrument] | None = None) -> list[FundingSnapshot]:
        self.fetch_funding_rates_calls.append(list(instruments or []))
        return list(self._snapshots)


class FakeRepository:
    instances: list["FakeRepository"] = []

    def __init__(self, session):
        self.session = session
        self.exchanges = []
        self.instruments = []
        self.snapshots = []
        self.health_events = []
        self.__class__.instances.append(self)

    async def upsert_exchange(self, exchange):
        self.exchanges.append(exchange)

    async def upsert_instruments(self, instruments):
        self.instruments.append(list(instruments))

    async def insert_funding_snapshots(self, snapshots):
        self.snapshots.append(list(snapshots))

    async def insert_health_events(self, events):
        self.health_events.append(list(events))


class FakeSession:
    def __init__(self):
        self.commits = 0

    async def commit(self):
        self.commits += 1


class FakeSessionContext:
    def __init__(self, session: FakeSession):
        self.session = session

    async def __aenter__(self) -> FakeSession:
        return self.session

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None


class FakeSessionMaker:
    def __init__(self, session: FakeSession):
        self.session = session

    def __call__(self) -> FakeSessionContext:
        return FakeSessionContext(self.session)


@pytest.fixture
def settings():
    return service_module.Settings(
        EXCHANGES="hyperliquid",
        SYMBOL_DISCOVERY_INTERVAL_SECONDS=900,
        ADAPTER_MAX_RETRIES=3,
        ADAPTER_RETRY_BACKOFF_SECONDS=0.25,
    )


def _instrument(symbol: str = "BTC") -> Instrument:
    return Instrument(
        exchange="hyperliquid",
        external_symbol=symbol,
        normalized_symbol=symbol,
        base_asset=symbol,
        quote_asset="USD",
        category="perp",
    )


def _snapshot(symbol: str = "BTC") -> FundingSnapshot:
    return FundingSnapshot(
        exchange="hyperliquid",
        symbol=symbol,
        funding_rate=Decimal("0.001"),
    )


@pytest.mark.asyncio
async def test__run_once__discovers_symbols_caches_results_and_commits(monkeypatch, settings):
    FakeRepository.instances.clear()
    instrument = _instrument()
    snapshot = _snapshot()
    adapter = FakeAdapter("hyperliquid", instruments=[instrument], snapshots=[snapshot])
    session = FakeSession()
    monkeypatch.setattr(service_module, "get_exchange_adapters", lambda exchanges: [adapter])
    monkeypatch.setattr(service_module, "get_session_maker", lambda: FakeSessionMaker(session))
    monkeypatch.setattr(service_module, "Repository", FakeRepository)
    service = IngestionService(settings)

    await service.run_once()

    repo = FakeRepository.instances[-1]
    assert adapter.fetch_instruments_calls == 1
    assert adapter.fetch_funding_rates_calls == [[instrument]]
    assert len(repo.exchanges) == 1
    assert repo.instruments == [[instrument]]
    assert repo.snapshots == [[snapshot]]
    assert session.commits == 1
    assert service._instrument_cache["hyperliquid"] == [instrument]
    assert service._next_symbol_discovery_at["hyperliquid"] > datetime.now(timezone.utc)
    health_events = repo.health_events[0]
    assert [event.status for event in health_events] == ["ok", "ok"]
    assert "source=live" in health_events[0].message


@pytest.mark.asyncio
async def test__run_once__reuses_cached_symbols_before_next_discovery(monkeypatch, settings):
    FakeRepository.instances.clear()
    instrument = _instrument()
    adapter = FakeAdapter("hyperliquid", instruments=[instrument], snapshots=[_snapshot()])
    session = FakeSession()
    monkeypatch.setattr(service_module, "get_exchange_adapters", lambda exchanges: [adapter])
    monkeypatch.setattr(service_module, "get_session_maker", lambda: FakeSessionMaker(session))
    monkeypatch.setattr(service_module, "Repository", FakeRepository)
    service = IngestionService(settings)
    service._instrument_cache["hyperliquid"] = [instrument]
    service._next_symbol_discovery_at["hyperliquid"] = datetime.now(timezone.utc) + timedelta(minutes=5)

    await service.run_once()

    repo = FakeRepository.instances[-1]
    assert adapter.fetch_instruments_calls == 0
    assert adapter.fetch_funding_rates_calls == [[instrument]]
    assert repo.instruments == []
    assert "source=cache" in repo.health_events[0][0].message


@pytest.mark.asyncio
async def test__run_once__records_error_health_event_when_adapter_fails(monkeypatch, settings):
    FakeRepository.instances.clear()
    adapter = FakeAdapter("hyperliquid", fail_on_instruments=True)
    session = FakeSession()
    monkeypatch.setattr(service_module, "get_exchange_adapters", lambda exchanges: [adapter])
    monkeypatch.setattr(service_module, "get_session_maker", lambda: FakeSessionMaker(session))
    monkeypatch.setattr(service_module, "Repository", FakeRepository)
    service = IngestionService(settings)

    await service.run_once()

    repo = FakeRepository.instances[-1]
    assert repo.snapshots == []
    assert len(repo.health_events[0]) == 1
    assert repo.health_events[0][0].status == "error"
    assert repo.health_events[0][0].message == "instrument fetch failed"
    assert session.commits == 1


def test__should_discover_symbols__depends_on_cache_and_schedule(settings):
    service = IngestionService(settings)
    now = datetime.now(timezone.utc)

    assert service._should_discover_symbols("hyperliquid", now) is True

    service._next_symbol_discovery_at["hyperliquid"] = now + timedelta(minutes=5)
    assert service._should_discover_symbols("hyperliquid", now) is True

    service._instrument_cache["hyperliquid"] = [_instrument()]
    assert service._should_discover_symbols("hyperliquid", now) is False
    assert service._should_discover_symbols("hyperliquid", now + timedelta(minutes=6)) is True


@pytest.mark.asyncio
async def test__call_with_retry__retries_with_exponential_backoff(monkeypatch, settings):
    service = IngestionService(settings)
    attempts = {"count": 0}
    sleeps: list[float] = []

    async def flaky():
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise RuntimeError("retry me")
        return "ok"

    async def fake_sleep(delay: float):
        sleeps.append(delay)

    monkeypatch.setattr(service_module.asyncio, "sleep", fake_sleep)

    result = await service._call_with_retry(flaky, op_name="hyperliquid.fetch_instruments")

    assert result == "ok"
    assert attempts["count"] == 3
    assert sleeps == [0.25, 0.5]


@pytest.mark.asyncio
async def test__call_with_retry__raises_after_max_attempts(settings):
    service = IngestionService(settings)
    attempts = {"count": 0}

    async def always_fail():
        attempts["count"] += 1
        raise RuntimeError("still broken")

    with pytest.raises(RuntimeError, match="still broken"):
        await service._call_with_retry(always_fail, op_name="hyperliquid.fetch_instruments")

    assert attempts["count"] == settings.adapter_max_retries


@pytest.mark.asyncio
async def test__run_forever__logs_failure_and_sleeps_between_cycles(monkeypatch, settings):
    service = IngestionService(settings)
    calls = {"count": 0}
    sleeps: list[int] = []

    async def fake_run_once():
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("boom")
        raise asyncio.CancelledError()

    async def fake_sleep(delay: int):
        sleeps.append(delay)

    monkeypatch.setattr(service, "run_once", fake_run_once)
    monkeypatch.setattr(service_module.asyncio, "sleep", fake_sleep)

    with pytest.raises(asyncio.CancelledError):
        await service.run_forever()

    assert calls["count"] == 2
    assert sleeps == [settings.ingest_interval_seconds]
