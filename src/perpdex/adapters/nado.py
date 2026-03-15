from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import logging
from typing import Any

import httpx

from perpdex.adapters.base import ExchangeAdapter
from perpdex.domain.funding import normalize_funding_rate
from perpdex.domain.models import FundingSnapshot, Instrument

logger = logging.getLogger(__name__)


class NadoAdapter(ExchangeAdapter):
    """Nado public market-data adapter (symbol + funding ingestion)."""

    name = "nado"
    timeout_seconds = 20
    gateway_url = "https://gateway.prod.nado.xyz"
    archive_url = "https://archive.prod.nado.xyz/v1"
    request_headers = {"Accept-Encoding": "gzip, br, deflate"}
    funding_scale = Decimal("1e18")
    funding_interval_hours = 24
    funding_interval_seconds = 24 * 3600

    async def fetch_instruments(self) -> list[Instrument]:
        payload = await self._get_pairs()
        if not isinstance(payload, list):
            return []

        instruments: list[Instrument] = []
        for item in payload:
            if not isinstance(item, dict):
                continue

            symbol = _coerce_str(item.get("ticker_id"))
            base = _coerce_str(item.get("base"))
            quote = _coerce_str(item.get("quote"))
            product_id = item.get("product_id")

            if not symbol or not base or not quote or product_id is None:
                continue
            if not base.endswith("-PERP"):
                continue

            normalized_symbol = base[: -len("-PERP")]
            instruments.append(
                Instrument(
                    exchange=self.name,
                    external_symbol=symbol,
                    normalized_symbol=normalized_symbol,
                    base_asset=normalized_symbol,
                    quote_asset=quote,
                    category="perp",
                    is_tradfi=_is_tradfi_symbol(symbol),
                )
            )

        return instruments

    async def fetch_funding_rates(
        self, instruments: list[Instrument] | None = None
    ) -> list[FundingSnapshot]:
        pairs = await self._get_pairs()
        if not isinstance(pairs, list):
            return []

        symbol_filter = {item.external_symbol for item in instruments} if instruments else None
        selected_pairs = []
        for item in pairs:
            if not isinstance(item, dict):
                continue

            symbol = _coerce_str(item.get("ticker_id"))
            base = _coerce_str(item.get("base"))
            product_id = item.get("product_id")
            if not symbol or not base or product_id is None or not base.endswith("-PERP"):
                continue
            if symbol_filter is not None and symbol not in symbol_filter:
                continue
            selected_pairs.append((symbol, product_id))

        if not selected_pairs:
            return []

        payload = {
            "funding_rates": {"product_ids": [product_id for _, product_id in selected_pairs]}
        }
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            headers=self.request_headers,
        ) as client:
            try:
                response = await client.post(self.archive_url, json=payload)
                response.raise_for_status()
                rows = response.json()
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Nado fetch_funding_rates could not reach public archive endpoint; returning empty result. Details: %s",
                    exc,
                )
                return []

        if not isinstance(rows, dict):
            return []

        by_product_id = {
            str(item.get("product_id")): item
            for item in rows.values()
            if isinstance(item, dict) and item.get("product_id") is not None
        }

        snapshots: list[FundingSnapshot] = []
        for symbol, product_id in selected_pairs:
            latest = by_product_id.get(str(product_id))
            if not latest:
                continue

            funding_rate_raw = _funding_rate_from_x18(latest.get("funding_rate_x18"))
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
                    funding_time=_datetime_or_none(latest.get("update_time")),
                    raw_payload=latest,
                )
            )

        return snapshots

    async def _get_pairs(self) -> Any | None:
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            headers=self.request_headers,
        ) as client:
            try:
                response = await client.get(f"{self.gateway_url}/v2/pairs")
                response.raise_for_status()
                return response.json()
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Nado fetch_instruments could not reach public gateway endpoint; returning empty result. Details: %s",
                    exc,
                )
                return None


def _coerce_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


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
            try:
                return datetime.fromtimestamp(float(text), tz=timezone.utc)
            except ValueError:
                return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def _funding_rate_from_x18(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value)) / NadoAdapter.funding_scale
    except (InvalidOperation, ValueError, TypeError):
        return None


def _is_tradfi_symbol(symbol: str) -> bool:
    upper = symbol.upper()
    hints = ("SPX", "NDX", "DJI", "DAX", "FTSE", "XAU", "GOLD", "WTI", "EUR", "JPY", "GBP")
    return any(hint in upper for hint in hints)
