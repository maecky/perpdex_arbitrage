from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

import pytest
from sqlalchemy import text

from perpdex.db import session as session_module
from perpdex.db.migrate import run_migrations
from perpdex.db.session import get_engine, get_session_maker
from perpdex.domain.models import Exchange, FundingSnapshot, Instrument


@dataclass
class RecordedCall:
    query: str
    params: object


class FakeMappingsResult:
    def __init__(self, rows: Iterable[dict]):
        self._rows = list(rows)

    def all(self) -> list[dict]:
        return self._rows


class FakeExecuteResult:
    def __init__(self, rows: Iterable[dict] | None = None, scalar_value: object = None):
        self._rows = list(rows or [])
        self._scalar_value = scalar_value

    def mappings(self) -> FakeMappingsResult:
        return FakeMappingsResult(self._rows)

    def scalar_one(self) -> object:
        return self._scalar_value


class FakeAsyncSession:
    def __init__(self, results: Iterable[FakeExecuteResult] | None = None):
        self.calls: list[RecordedCall] = []
        self._results = list(results or [])

    async def execute(self, query, params=None):
        compiled = str(query)
        self.calls.append(RecordedCall(query=compiled, params=params))
        if self._results:
            return self._results.pop(0)
        return FakeExecuteResult()


@pytest.fixture
async def migrated_database():
    if session_module._engine is not None:
        await session_module._engine.dispose()
    session_module._engine = None
    session_module._session_maker = None
    await run_migrations()
    yield
    await get_engine().dispose()
    session_module._engine = None
    session_module._session_maker = None


@pytest.fixture
async def db_session(migrated_database):
    session_maker = get_session_maker()
    async with session_maker() as session:
        await session.execute(
            text("TRUNCATE TABLE funding_snapshots, ingestion_health, instruments, exchanges CASCADE")
        )
        await session.commit()
        yield session
        await session.rollback()


@pytest.fixture
async def seeded_market_data(db_session):
    from perpdex.db.repository import Repository

    await db_session.execute(
        text("TRUNCATE TABLE funding_snapshots, ingestion_health, instruments, exchanges CASCADE")
    )
    await db_session.commit()

    repo = Repository(db_session)
    await repo.upsert_exchange(Exchange(code="hyperliquid", name="Hyperliquid", venue_type="dex"))
    await repo.upsert_exchange(Exchange(code="nado", name="Nado", venue_type="dex"))
    await repo.upsert_instruments(
        [
            Instrument(
                exchange="hyperliquid",
                external_symbol="BTC-PERP",
                normalized_symbol="BTC",
                base_asset="BTC",
                quote_asset="USD",
                category="perp",
            ),
            Instrument(
                exchange="nado",
                external_symbol="ETH-USD",
                normalized_symbol="ETH",
                base_asset="ETH",
                quote_asset="USD",
                category="perp",
            ),
        ]
    )
    await repo.insert_funding_snapshots(
        [
            FundingSnapshot(
                exchange="hyperliquid",
                symbol="BTC",
                funding_rate=Decimal("0.001"),
                mark_price=Decimal("101"),
                index_price=Decimal("100"),
            ),
            FundingSnapshot(
                exchange="hyperliquid",
                symbol="BTC",
                funding_rate=Decimal("0.002"),
                mark_price=Decimal("102"),
                index_price=Decimal("101"),
            ),
            FundingSnapshot(
                exchange="nado",
                symbol="ETH",
                funding_rate=Decimal("0.003"),
                mark_price=Decimal("201"),
                index_price=Decimal("200"),
            ),
        ]
    )
    await db_session.commit()
    return db_session
