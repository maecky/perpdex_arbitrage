from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(slots=True)
class Exchange:
    code: str
    name: str
    venue_type: str = "dex"
    active: bool = True


@dataclass(slots=True)
class Instrument:
    exchange: str
    external_symbol: str
    normalized_symbol: str
    base_asset: str | None = None
    quote_asset: str | None = None
    category: str | None = None
    is_tradfi: bool = False
    active: bool = True


@dataclass(slots=True)
class FundingSnapshot:
    exchange: str
    symbol: str
    funding_rate: Decimal
    funding_time: datetime | None = None
    mark_price: Decimal | None = None
    index_price: Decimal | None = None
    open_interest: Decimal | None = None
    ts: datetime = field(default_factory=utcnow)
    raw_payload: dict | None = None


@dataclass(slots=True)
class IngestionHealthEvent:
    exchange: str
    channel: str
    status: str
    latency_ms: int | None = None
    message: str | None = None
    ts: datetime = field(default_factory=utcnow)
