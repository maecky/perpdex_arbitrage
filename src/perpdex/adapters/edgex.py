from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import logging
from typing import Any

import httpx

from perpdex.adapters.base import ExchangeAdapter
from perpdex.domain.funding import (
    HOURLY_FUNDING_INTERVAL_HOURS,
    HOURLY_FUNDING_INTERVAL_SECONDS,
    normalize_funding_rate,
)
from perpdex.domain.models import FundingSnapshot, Instrument

logger = logging.getLogger(__name__)


class EdgeXAdapter(ExchangeAdapter):
    """EdgeX public market-data adapter (symbol + funding ingestion)."""

    name = "edgex"
    timeout_seconds = 20
    base_url = "https://pro.edgex.exchange"
    request_headers = {"Accept-Encoding": "identity"}

    async def fetch_instruments(self) -> list[Instrument]:
        payload = await self._get("/api/v1/public/meta/getMetaData", operation="fetch_instruments")
        if payload is None:
            return []

        data = payload.get("data", {})
        if not isinstance(data, dict):
            return []

        coins = data.get("coinList", [])
        contracts = data.get("contractList", [])
        coin_by_id = {
            str(item.get("coinId")): item
            for item in coins
            if isinstance(item, dict) and item.get("coinId")
        }

        instruments: list[Instrument] = []
        for item in contracts:
            if not isinstance(item, dict):
                continue

            symbol = _coerce_str(item.get("contractName"))
            if not symbol:
                continue

            base_coin = coin_by_id.get(str(item.get("baseCoinId", "")), {})
            quote_coin = coin_by_id.get(str(item.get("quoteCoinId", "")), {})
            base_asset = _coerce_str(base_coin.get("coinName")) or _base_from_symbol(symbol)
            quote_asset = _coerce_str(quote_coin.get("coinName")) or "USD"
            is_stock = bool(item.get("isStock"))

            instruments.append(
                Instrument(
                    exchange=self.name,
                    external_symbol=symbol,
                    normalized_symbol=_base_from_symbol(symbol),
                    base_asset=base_asset,
                    quote_asset=quote_asset,
                    category="equity" if is_stock else "perp",
                    is_tradfi=is_stock or _is_tradfi_symbol(symbol),
                    active=bool(item.get("enableDisplay", True) and item.get("enableTrade", True)),
                )
            )

        return instruments

    async def fetch_funding_rates(
        self, instruments: list[Instrument] | None = None
    ) -> list[FundingSnapshot]:
        payload = await self._get(
            "/api/v1/public/meta/getMetaData", operation="fetch_funding_rates"
        )
        if payload is None:
            return []

        data = payload.get("data", {})
        if not isinstance(data, dict):
            return []

        contracts = data.get("contractList", [])
        symbol_filter = {item.external_symbol for item in instruments} if instruments else None
        selected_contracts = []
        for item in contracts:
            if not isinstance(item, dict):
                continue
            symbol = _coerce_str(item.get("contractName"))
            contract_id = _coerce_str(item.get("contractId"))
            if not symbol or not contract_id:
                continue
            if symbol_filter is not None and symbol not in symbol_filter:
                continue
            selected_contracts.append((symbol, contract_id))

        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            headers=self.request_headers,
        ) as client:
            tasks = [
                self._fetch_contract_funding(client=client, symbol=symbol, contract_id=contract_id)
                for symbol, contract_id in selected_contracts
            ]
            rows = await asyncio.gather(*tasks)

        return [row for row in rows if row is not None]

    async def _fetch_contract_funding(
        self, client: httpx.AsyncClient, symbol: str, contract_id: str
    ) -> FundingSnapshot | None:
        try:
            response = await client.get(
                f"{self.base_url}/api/v1/public/funding/getLatestFundingRate",
                params={"contractId": contract_id},
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "EdgeX funding lookup failed for %s; skipping. Details: %s",
                symbol,
                exc,
            )
            return None

        rows = payload.get("data", [])
        if not isinstance(rows, list) or not rows:
            return None

        latest = rows[0]
        if not isinstance(latest, dict):
            return None

        funding_rate_raw = _decimal_or_none(latest.get("fundingRate"))
        if funding_rate_raw is None:
            return None

        funding_interval_minutes = latest.get("fundingRateIntervalMin")
        funding_interval_hours = _funding_interval_hours(funding_interval_minutes)
        funding_interval_seconds = _funding_interval_seconds(funding_interval_minutes)

        return FundingSnapshot(
            exchange=self.name,
            symbol=symbol,
            funding_rate=normalize_funding_rate(funding_rate_raw, funding_interval_seconds),
            funding_rate_raw=funding_rate_raw,
            funding_interval_hours=funding_interval_hours,
            funding_interval_seconds=funding_interval_seconds,
            funding_time=_datetime_or_none(
                latest.get("fundingTimestamp") or latest.get("fundingTime")
            ),
            mark_price=_decimal_or_none(latest.get("markPrice")),
            index_price=_decimal_or_none(latest.get("indexPrice") or latest.get("oraclePrice")),
            raw_payload=latest,
        )

    async def _get(self, path: str, operation: str) -> dict[str, Any] | None:
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            headers=self.request_headers,
        ) as client:
            try:
                response = await client.get(f"{self.base_url}{path}")
                response.raise_for_status()
                payload = response.json()
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "EdgeX %s could not reach public endpoint %s; returning empty result. Details: %s",
                    operation,
                    path,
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
        if text.isdigit():
            ts = float(text)
            if ts > 1_000_000_000_000:
                ts /= 1000
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def _is_tradfi_symbol(symbol: str) -> bool:
    upper = symbol.upper()
    hints = ("SPX", "NDX", "DJI", "DAX", "FTSE", "XAU", "GOLD", "WTI", "EUR", "JPY", "GBP")
    return any(hint in upper for hint in hints)


def _funding_interval_hours(value: Any) -> int:
    if value is None:
        return HOURLY_FUNDING_INTERVAL_HOURS
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        return HOURLY_FUNDING_INTERVAL_HOURS
    if minutes <= 0:
        return HOURLY_FUNDING_INTERVAL_HOURS
    return max(HOURLY_FUNDING_INTERVAL_HOURS, minutes // 60)


def _funding_interval_seconds(value: Any) -> int:
    if value is None:
        return HOURLY_FUNDING_INTERVAL_SECONDS
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        return HOURLY_FUNDING_INTERVAL_SECONDS
    if minutes <= 0:
        return HOURLY_FUNDING_INTERVAL_SECONDS
    return minutes * 60
