from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging
from typing import TypeVar

from perpdex.adapters.registry import get_exchange_adapters
from perpdex.config import Settings
from perpdex.db.repository import Repository
from perpdex.db.session import get_session_maker
from perpdex.domain.models import Exchange, IngestionHealthEvent, Instrument

logger = logging.getLogger(__name__)
T = TypeVar("T")


class IngestionService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._instrument_cache: dict[str, list[Instrument]] = {}
        self._next_symbol_discovery_at: dict[str, datetime] = {}

    async def run_forever(self) -> None:
        while True:
            try:
                await self.run_once()
            except Exception:  # noqa: BLE001
                logger.exception("ingestion cycle failed")
            await asyncio.sleep(self.settings.ingest_interval_seconds)

    async def run_once(self) -> None:
        adapters = get_exchange_adapters(self.settings.enabled_exchanges)
        session_maker = get_session_maker()
        now = datetime.now(timezone.utc)

        async with session_maker() as session:
            repo = Repository(session)

            for adapter in adapters:
                health_events: list[IngestionHealthEvent] = []
                await repo.upsert_exchange(
                    Exchange(code=adapter.name, name=adapter.name.capitalize(), venue_type="dex")
                )

                try:
                    should_discover_symbols = self._should_discover_symbols(adapter.name, now)
                    if should_discover_symbols:
                        instruments = await self._call_with_retry(
                            adapter.fetch_instruments,
                            op_name=f"{adapter.name}.fetch_instruments",
                        )
                        await repo.upsert_instruments(instruments)
                        self._instrument_cache[adapter.name] = instruments
                        self._next_symbol_discovery_at[adapter.name] = now + timedelta(
                            seconds=self.settings.symbol_discovery_interval_seconds
                        )
                    else:
                        instruments = self._instrument_cache.get(adapter.name, [])

                    snapshots = await self._call_with_retry(
                        adapter.fetch_funding_rates,
                        instruments,
                        op_name=f"{adapter.name}.fetch_funding_rates",
                    )
                    await repo.insert_funding_snapshots(snapshots)

                    source = "live" if should_discover_symbols else "cache"
                    health_events.extend(
                        [
                            IngestionHealthEvent(
                                exchange=adapter.name,
                                channel="funding",
                                status="ok",
                                message=(
                                    f"instruments={len(instruments)} (source={source}), "
                                    f"funding={len(snapshots)}"
                                ),
                            ),
                            IngestionHealthEvent(
                                exchange=adapter.name,
                                channel="heartbeat",
                                status="ok",
                                message="ingestion cycle completed",
                            ),
                        ]
                    )
                except Exception as exc:  # noqa: BLE001
                    health_events.append(
                        IngestionHealthEvent(
                            exchange=adapter.name,
                            channel="funding",
                            status="error",
                            message=str(exc),
                        )
                    )

                await repo.insert_health_events(health_events)
                await session.commit()

    def _should_discover_symbols(self, exchange: str, now: datetime) -> bool:
        next_discovery = self._next_symbol_discovery_at.get(exchange)
        if next_discovery is None:
            return True
        if exchange not in self._instrument_cache:
            return True
        return now >= next_discovery

    async def _call_with_retry(self, func, *args, op_name: str) -> T:
        max_attempts = max(1, self.settings.adapter_max_retries)
        attempt = 1
        while True:
            try:
                return await func(*args)
            except Exception:  # noqa: BLE001
                if attempt >= max_attempts:
                    raise

                sleep_for = self.settings.adapter_retry_backoff_seconds * (2 ** (attempt - 1))
                logger.warning(
                    "adapter call failed (%s), attempt %s/%s, retrying in %.2fs",
                    op_name,
                    attempt,
                    max_attempts,
                    sleep_for,
                    exc_info=True,
                )
                await asyncio.sleep(sleep_for)
                attempt += 1
