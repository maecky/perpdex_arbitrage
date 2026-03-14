from __future__ import annotations

import asyncio
import logging

from perpdex.config import get_settings
from perpdex.db.migrate import run_migrations
from perpdex.ingestion.service import IngestionService


async def _main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()

    await run_migrations()

    service = IngestionService(settings)
    await service.run_forever()


if __name__ == "__main__":
    asyncio.run(_main())
