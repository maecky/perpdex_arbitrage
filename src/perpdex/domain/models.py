from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from perpdex.domain.funding import HOURLY_FUNDING_INTERVAL_HOURS, HOURLY_FUNDING_INTERVAL_SECONDS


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
    funding_rate_raw: Decimal | None = None
    funding_interval_hours: int = HOURLY_FUNDING_INTERVAL_HOURS
    funding_interval_seconds: int = HOURLY_FUNDING_INTERVAL_SECONDS
    funding_time: datetime | None = None
    mark_price: Decimal | None = None
    index_price: Decimal | None = None
    open_interest: Decimal | None = None
    ts: datetime = field(default_factory=utcnow)
    raw_payload: dict | None = None

    def __post_init__(self) -> None:
        if self.funding_interval_hours <= 0:
            raise ValueError("funding_interval_hours must be positive")
        if self.funding_interval_seconds <= 0:
            raise ValueError("funding_interval_seconds must be positive")
        if self.funding_rate_raw is None:
            self.funding_rate_raw = self.funding_rate


@dataclass(slots=True)
class IngestionHealthEvent:
    exchange: str
    channel: str
    status: str
    latency_ms: int | None = None
    message: str | None = None
    ts: datetime = field(default_factory=utcnow)
