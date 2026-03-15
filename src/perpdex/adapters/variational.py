from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import logging
from typing import Any

import httpx

from perpdex.adapters.base import ExchangeAdapter
from perpdex.domain.funding import (
    HOURLY_FUNDING_INTERVAL_HOURS,
    HOURLY_FUNDING_INTERVAL_SECONDS,
)
from perpdex.domain.models import FundingSnapshot, Instrument

logger = logging.getLogger(__name__)


class VariationalAdapter(ExchangeAdapter):
    """Variational public market-data adapter (symbol + funding ingestion)."""

    name = "variational"
    timeout_seconds = 20
    stats_url = "https://omni-client-api.prod.ap-northeast-1.variational.io/metadata/stats"
    annual_hours = Decimal("8760")

    async def fetch_instruments(self) -> list[Instrument]:
        payload = await self._fetch_stats("fetch_instruments")
        if payload is None:
            return []

        rows = payload.get("listings", [])
        if not isinstance(rows, list):
            return []

        instruments: list[Instrument] = []
        for item in rows:
            if not isinstance(item, dict):
                continue

            symbol = _coerce_str(item.get("ticker"))
            name = _coerce_str(item.get("name"))
            if not symbol:
                continue

            instruments.append(
                Instrument(
                    exchange=self.name,
                    external_symbol=symbol,
                    normalized_symbol=symbol.upper(),
                    base_asset=name or symbol.upper(),
                    quote_asset="USD",
                    category="perp",
                    is_tradfi=_is_tradfi_symbol(symbol, name),
                )
            )

        return instruments

    async def fetch_funding_rates(
        self, instruments: list[Instrument] | None = None
    ) -> list[FundingSnapshot]:
        payload = await self._fetch_stats("fetch_funding_rates")
        if payload is None:
            return []

        rows = payload.get("listings", [])
        if not isinstance(rows, list):
            return []

        symbol_filter = {item.external_symbol for item in instruments} if instruments else None
        snapshots: list[FundingSnapshot] = []
        for item in rows:
            if not isinstance(item, dict):
                continue

            symbol = _coerce_str(item.get("ticker"))
            if not symbol:
                continue
            if symbol_filter is not None and symbol not in symbol_filter:
                continue

            funding_rate_raw = _decimal_or_none(item.get("funding_rate"))
            if funding_rate_raw is None:
                continue

            funding_interval_seconds = _funding_interval_seconds(item.get("funding_interval_s"))
            funding_interval_hours = max(
                HOURLY_FUNDING_INTERVAL_HOURS, funding_interval_seconds // 3600
            )

            open_interest = _open_interest(item.get("open_interest"))
            quotes = item.get("quotes", {})
            updated_at = quotes.get("updated_at") if isinstance(quotes, dict) else None

            snapshots.append(
                FundingSnapshot(
                    exchange=self.name,
                    symbol=symbol,
                    funding_rate=funding_rate_raw / self.annual_hours,
                    funding_rate_raw=funding_rate_raw,
                    funding_interval_hours=funding_interval_hours,
                    funding_interval_seconds=funding_interval_seconds,
                    funding_time=_datetime_or_none(updated_at),
                    mark_price=_decimal_or_none(item.get("mark_price")),
                    open_interest=open_interest,
                    raw_payload=item,
                )
            )

        return snapshots

    async def _fetch_stats(self, operation: str) -> dict[str, Any] | None:
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            try:
                response = await client.get(self.stats_url, headers={"Accept-Encoding": "identity"})
                response.raise_for_status()
                payload = response.json()
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Variational %s could not reach live stats endpoint; returning empty result. Details: %s",
                    operation,
                    exc,
                )
                return None

        if not isinstance(payload, dict):
            return None
        return payload


def _coerce_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _decimal_or_none(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _datetime_or_none(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1_000_000_000_000:
            ts /= 1000
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    if isinstance(value, str):
        text = value.strip().replace("Z", "+00:00")
        if not text:
            return None
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def _open_interest(value: Any) -> Decimal | None:
    if not isinstance(value, dict):
        return None
    long_value = _decimal_or_none(value.get("long_open_interest")) or Decimal("0")
    short_value = _decimal_or_none(value.get("short_open_interest")) or Decimal("0")
    total = long_value + short_value
    return total if total != 0 else None


def _funding_interval_seconds(value: Any) -> int:
    if value is None:
        return HOURLY_FUNDING_INTERVAL_SECONDS
    try:
        seconds = int(value)
    except (TypeError, ValueError):
        return HOURLY_FUNDING_INTERVAL_SECONDS
    if seconds <= 0:
        return HOURLY_FUNDING_INTERVAL_SECONDS
    return seconds


def _is_tradfi_symbol(symbol: str, name: str | None = None) -> bool:
    upper = f"{symbol} {name or ''}".upper()
    hints = ("SPX", "NDX", "DJI", "DAX", "FTSE", "XAU", "GOLD", "WTI", "EUR", "JPY", "GBP")
    return any(hint in upper for hint in hints)
