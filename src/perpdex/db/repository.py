from __future__ import annotations

from dataclasses import asdict
import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from perpdex.domain.models import Exchange, FundingSnapshot, IngestionHealthEvent, Instrument


class Repository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert_exchange(self, exchange: Exchange) -> None:
        await self.session.execute(
            text(
                """
                INSERT INTO exchanges (code, name, venue_type, active)
                VALUES (:code, :name, :venue_type, :active)
                ON CONFLICT (code)
                DO UPDATE SET
                  name = EXCLUDED.name,
                  venue_type = EXCLUDED.venue_type,
                  active = EXCLUDED.active
                """
            ),
            asdict(exchange),
        )

    async def upsert_instruments(self, instruments: list[Instrument]) -> None:
        if not instruments:
            return
        await self.session.execute(
            text(
                """
                INSERT INTO instruments (
                  exchange_code,
                  external_symbol,
                  normalized_symbol,
                  base_asset,
                  quote_asset,
                  category,
                  is_tradfi,
                  active
                )
                VALUES (
                  :exchange,
                  :external_symbol,
                  :normalized_symbol,
                  :base_asset,
                  :quote_asset,
                  :category,
                  :is_tradfi,
                  :active
                )
                ON CONFLICT (exchange_code, external_symbol)
                DO UPDATE SET
                  normalized_symbol = EXCLUDED.normalized_symbol,
                  base_asset = EXCLUDED.base_asset,
                  quote_asset = EXCLUDED.quote_asset,
                  category = EXCLUDED.category,
                  is_tradfi = EXCLUDED.is_tradfi,
                  active = EXCLUDED.active,
                  updated_at = NOW()
                """
            ),
            [asdict(item) for item in instruments],
        )

    async def insert_funding_snapshots(self, snapshots: list[FundingSnapshot]) -> None:
        if not snapshots:
            return

        rows = []
        for snap in snapshots:
            rows.append(
                {
                    "ts": snap.ts,
                    "exchange_code": snap.exchange,
                    "symbol": snap.symbol,
                    "funding_rate": snap.funding_rate,
                    "funding_rate_raw": snap.funding_rate_raw,
                    "funding_interval_hours": snap.funding_interval_hours,
                    "funding_interval_seconds": snap.funding_interval_seconds,
                    "funding_time": snap.funding_time,
                    "mark_price": snap.mark_price,
                    "index_price": snap.index_price,
                    "open_interest": snap.open_interest,
                    "raw_payload": json.dumps(snap.raw_payload)
                    if snap.raw_payload is not None
                    else None,
                }
            )

        await self.session.execute(
            text(
                """
                INSERT INTO funding_snapshots (
                  ts,
                  exchange_code,
                  symbol,
                  funding_rate,
                  funding_rate_raw,
                  funding_interval_hours,
                  funding_interval_seconds,
                  funding_time,
                  mark_price,
                  index_price,
                  open_interest,
                  raw_payload
                )
                VALUES (
                  :ts,
                  :exchange_code,
                  :symbol,
                  :funding_rate,
                  :funding_rate_raw,
                  :funding_interval_hours,
                  :funding_interval_seconds,
                  :funding_time,
                  :mark_price,
                  :index_price,
                  :open_interest,
                  CAST(:raw_payload AS JSONB)
                )
                """
            ),
            rows,
        )

    async def insert_health_events(self, events: list[IngestionHealthEvent]) -> None:
        if not events:
            return

        rows = []
        for event in events:
            rows.append(
                {
                    "ts": event.ts,
                    "exchange_code": event.exchange,
                    "channel": event.channel,
                    "status": event.status,
                    "latency_ms": event.latency_ms,
                    "message": event.message,
                    "raw_payload": None,
                }
            )

        await self.session.execute(
            text(
                """
                INSERT INTO ingestion_health (
                  ts,
                  exchange_code,
                  channel,
                  status,
                  latency_ms,
                  message,
                  raw_payload
                )
                VALUES (
                  :ts,
                  :exchange_code,
                  :channel,
                  :status,
                  :latency_ms,
                  :message,
                  CAST(:raw_payload AS JSONB)
                )
                """
            ),
            rows,
        )

    async def list_exchanges(self) -> list[dict]:
        result = await self.session.execute(
            text(
                """
                SELECT code, name, venue_type, active, created_at
                FROM exchanges
                ORDER BY code
                """
            )
        )
        return [dict(row) for row in result.mappings().all()]

    async def list_instruments(self, exchange: str | None = None) -> list[dict]:
        if exchange:
            result = await self.session.execute(
                text(
                    """
                    SELECT exchange_code, external_symbol, normalized_symbol,
                           base_asset, quote_asset, category, is_tradfi, active, updated_at
                    FROM instruments
                    WHERE exchange_code = :exchange
                    ORDER BY external_symbol
                    """
                ),
                {"exchange": exchange},
            )
        else:
            result = await self.session.execute(
                text(
                    """
                    SELECT exchange_code, external_symbol, normalized_symbol,
                           base_asset, quote_asset, category, is_tradfi, active, updated_at
                    FROM instruments
                    ORDER BY exchange_code, external_symbol
                    """
                )
            )
        return [dict(row) for row in result.mappings().all()]

    async def funding_latest(
        self, exchange: str | None = None, symbol: str | None = None
    ) -> list[dict]:
        query = """
            SELECT DISTINCT ON (exchange_code, symbol)
                ts, exchange_code, symbol, funding_rate, funding_rate_raw, funding_interval_hours,
                funding_interval_seconds,
                funding_time, mark_price, index_price, open_interest
            FROM funding_snapshots
            """

        clauses = []
        params: dict = {}
        if exchange:
            clauses.append("exchange_code = :exchange")
            params["exchange"] = exchange
        if symbol:
            clauses.append("symbol = :symbol")
            params["symbol"] = symbol
        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        query += " ORDER BY exchange_code, symbol, ts DESC"
        result = await self.session.execute(text(query), params)
        return [dict(row) for row in result.mappings().all()]

    async def funding_history(
        self,
        symbol: str,
        exchange: str | None = None,
        limit: int = 500,
    ) -> list[dict]:
        query = """
            SELECT ts, exchange_code, symbol, funding_rate,
                   funding_rate_raw, funding_interval_hours, funding_interval_seconds,
                   funding_time, mark_price, index_price, open_interest
            FROM funding_snapshots
            WHERE symbol = :symbol
            """
        params: dict = {"symbol": symbol, "limit": limit}
        if exchange:
            query += " AND exchange_code = :exchange"
            params["exchange"] = exchange

        query += " ORDER BY ts DESC LIMIT :limit"
        result = await self.session.execute(text(query), params)
        return [dict(row) for row in result.mappings().all()]
