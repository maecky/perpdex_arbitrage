from __future__ import annotations

import asyncio
import logging

from perpdex.adapters.registry import get_exchange_adapters
from perpdex.config import Settings
from perpdex.db.repository import Repository
from perpdex.db.session import get_session_maker
from perpdex.domain.models import Exchange, IngestionHealthEvent

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(self, settings: Settings):
        self.settings = settings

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

        async with session_maker() as session:
            repo = Repository(session)

            for adapter in adapters:
                await repo.upsert_exchange(
                    Exchange(code=adapter.name, name=adapter.name.capitalize(), venue_type="dex")
                )

                try:
                    instruments = await adapter.fetch_instruments()
                    await repo.upsert_instruments(instruments)

                    snapshots = await adapter.fetch_funding_rates(instruments)
                    await repo.insert_funding_snapshots(snapshots)

                    await repo.insert_health_events(
                        [
                            IngestionHealthEvent(
                                exchange=adapter.name,
                                channel="funding",
                                status="ok",
                                message=f"instruments={len(instruments)}, funding={len(snapshots)}",
                            )
                        ]
                    )
                except Exception as exc:  # noqa: BLE001
                    await repo.insert_health_events(
                        [
                            IngestionHealthEvent(
                                exchange=adapter.name,
                                channel="funding",
                                status="error",
                                message=str(exc),
                            )
                        ]
                    )

            await session.commit()
