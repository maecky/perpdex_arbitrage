from __future__ import annotations

from fastapi import Depends, FastAPI, Query
from pathlib import Path
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import sys

# Allow running from repository root without installing the package.
_SRC_PATH = Path(__file__).resolve().parents[2] / "src"
if str(_SRC_PATH) not in sys.path:
    sys.path.insert(0, str(_SRC_PATH))

from perpdex.db.migrate import run_migrations
from perpdex.db.repository import Repository
from perpdex.db.session import get_db_session

app = FastAPI(title="PerpDex API", version="0.1.0")


@app.on_event("startup")
async def _startup() -> None:
    await run_migrations()


@app.get("/health")
async def health(session: AsyncSession = Depends(get_db_session)) -> dict:
    result = await session.execute(text("SELECT 1"))
    ok = result.scalar_one() == 1
    return {"status": "ok" if ok else "degraded"}


@app.get("/exchanges")
async def list_exchanges(session: AsyncSession = Depends(get_db_session)) -> list[dict]:
    repo = Repository(session)
    return await repo.list_exchanges()


@app.get("/instruments")
async def list_instruments(
    exchange: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    repo = Repository(session)
    return await repo.list_instruments(exchange=exchange)


@app.get("/funding/latest")
async def funding_latest(
    exchange: str | None = Query(default=None),
    symbol: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    repo = Repository(session)
    return await repo.funding_latest(exchange=exchange, symbol=symbol)


@app.get("/funding/history")
async def funding_history(
    symbol: str,
    exchange: str | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=5000),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    repo = Repository(session)
    return await repo.funding_history(symbol=symbol, exchange=exchange, limit=limit)
