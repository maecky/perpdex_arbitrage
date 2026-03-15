from __future__ import annotations

import inspect
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import logging
from typing import Any

from paradex_py import Paradex

from perpdex.adapters.base import ExchangeAdapter
from perpdex.domain.funding import normalize_funding_rate
from perpdex.domain.models import FundingSnapshot, Instrument

logger = logging.getLogger(__name__)


class ParadexAdapter(ExchangeAdapter):
    """Paradex market-data adapter backed by the official Paradex SDK."""

    name = "paradex"
    funding_interval_hours = 8
    funding_interval_seconds = 8 * 3600

    async def fetch_instruments(self) -> list[Instrument]:
        rows = await self._fetch_markets()
        instruments: list[Instrument] = []

        for item in rows:
            symbol = _coerce_str(item.get("symbol"))
            if not symbol:
                continue

            market_type = _coerce_str(item.get("market_type"))
            category = _coerce_str(item.get("kind")) or market_type
            normalized_symbol = _base_from_symbol(symbol)

            instruments.append(
                Instrument(
                    exchange=self.name,
                    external_symbol=symbol,
                    normalized_symbol=normalized_symbol,
                    base_asset=_coerce_str(item.get("base_currency")) or normalized_symbol,
                    quote_asset=_coerce_str(item.get("quote_currency")) or "USD",
                    category=category or "perp",
                    is_tradfi=_is_tradfi_symbol(symbol, category),
                    active=bool(item.get("active", True)),
                )
            )

        return instruments

    async def fetch_funding_rates(
        self, instruments: list[Instrument] | None = None
    ) -> list[FundingSnapshot]:
        if instruments:
            symbols = [item.external_symbol for item in instruments]
        else:
            symbols = [item.external_symbol for item in await self.fetch_instruments()]

        snapshots: list[FundingSnapshot] = []
        for symbol in symbols:
            rows = await self._fetch_funding_rows(symbol)
            if not rows:
                continue

            latest = rows[0]
            funding_rate_raw = _decimal_or_none(
                latest.get("funding_rate") or latest.get("fundingRate") or latest.get("rate")
            )
            if funding_rate_raw is None:
                continue

            snapshots.append(
                FundingSnapshot(
                    exchange=self.name,
                    symbol=symbol,
                    funding_rate=normalize_funding_rate(
                        funding_rate_raw, self.funding_interval_seconds
                    ),
                    funding_rate_raw=funding_rate_raw,
                    funding_interval_hours=self.funding_interval_hours,
                    funding_interval_seconds=self.funding_interval_seconds,
                    funding_time=_datetime_or_none(
                        latest.get("funding_time")
                        or latest.get("created_at")
                        or latest.get("timestamp")
                    ),
                    mark_price=_decimal_or_none(latest.get("mark_price")),
                    index_price=_decimal_or_none(latest.get("oracle_price")),
                    raw_payload=latest,
                )
            )

        return snapshots

    async def _fetch_markets(self) -> list[dict[str, Any]]:
        client = Paradex(env="prod")
        try:
            payload = client.api_client.fetch_markets()
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Paradex SDK market lookup failed; returning empty result. Details: %s", exc
            )
            return []
        finally:
            await _close_client(client)

        rows = payload.get("results", [])
        return [item for item in rows if isinstance(item, dict)]

    async def _fetch_funding_rows(self, symbol: str) -> list[dict[str, Any]]:
        client = Paradex(env="prod")
        try:
            payload = client.api_client.fetch_funding_data({"market": symbol})
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Paradex SDK funding lookup failed for %s; returning empty result. Details: %s",
                symbol,
                exc,
            )
            return []
        finally:
            await _close_client(client)

        rows = payload.get("results", [])
        filtered = [item for item in rows if isinstance(item, dict)]
        filtered.sort(
            key=lambda item: _sort_key(
                item.get("funding_time") or item.get("created_at") or item.get("timestamp")
            ),
            reverse=True,
        )
        return filtered


def _coerce_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _base_from_symbol(symbol: str) -> str:
    upper = symbol.upper()
    for delim in ("-", "/", "_"):
        if delim in upper:
            return upper.split(delim, 1)[0]
    for suffix in ("PERP", "USD", "USDT"):
        if upper.endswith(suffix) and len(upper) > len(suffix):
            return upper[: -len(suffix)].rstrip("-_/")
    return upper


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


def _sort_key(value: Any) -> float:
    parsed = _datetime_or_none(value)
    return parsed.timestamp() if parsed else 0.0


def _is_tradfi_symbol(symbol: str, category: str | None = None) -> bool:
    category_upper = (category or "").upper()
    if category_upper in {"INDEX", "FX", "FOREX", "COMMODITY", "EQUITY", "STOCK"}:
        return True
    upper = symbol.upper()
    hints = ("SPX", "NDX", "DJI", "DAX", "FTSE", "XAU", "GOLD", "WTI", "EUR", "JPY", "GBP")
    return any(hint in upper for hint in hints)


async def _close_client(client: Paradex) -> None:
    result = client.close()
    if inspect.isawaitable(result):
        await result
