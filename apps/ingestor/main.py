from __future__ import annotations

import asyncio
import logging
from pathlib import Path
import sys

# Allow running from repository root without installing the package.
_SRC_PATH = Path(__file__).resolve().parents[2] / "src"
if str(_SRC_PATH) not in sys.path:
    sys.path.insert(0, str(_SRC_PATH))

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
