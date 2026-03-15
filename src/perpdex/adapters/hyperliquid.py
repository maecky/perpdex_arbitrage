from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from perpdex.adapters.base import ExchangeAdapter
from perpdex.domain.funding import (
    HOURLY_FUNDING_INTERVAL_HOURS,
    HOURLY_FUNDING_INTERVAL_SECONDS,
    normalize_funding_rate,
)
from perpdex.domain.models import FundingSnapshot, Instrument


class HyperliquidAdapter(ExchangeAdapter):
    name = "hyperliquid"
    base_url = "https://api.hyperliquid.xyz"
    funding_interval_hours = HOURLY_FUNDING_INTERVAL_HOURS
    funding_interval_seconds = HOURLY_FUNDING_INTERVAL_SECONDS

    async def fetch_instruments(self) -> list[Instrument]:
        payload = {"type": "metaAndAssetCtxs"}
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(f"{self.base_url}/info", json=payload)
            response.raise_for_status()
            data = response.json()

        universe: list[dict[str, Any]] = []
        if isinstance(data, list) and data:
            meta = data[0]
            if isinstance(meta, dict):
                universe = meta.get("universe", []) or []

        instruments: list[Instrument] = []
        for item in universe:
            if not isinstance(item, dict):
                continue
            symbol = str(item.get("name") or "").strip()
            if not symbol:
                continue
            instruments.append(
                Instrument(
                    exchange=self.name,
                    external_symbol=symbol,
                    normalized_symbol=symbol,
                    base_asset=symbol,
                    quote_asset="USD",
                    category="perp",
                    is_tradfi=_is_tradfi_symbol(symbol),
                )
            )
        return instruments

    async def fetch_funding_rates(
        self, instruments: list[Instrument] | None = None
    ) -> list[FundingSnapshot]:
        payload = {"type": "metaAndAssetCtxs"}
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(f"{self.base_url}/info", json=payload)
            response.raise_for_status()
            data = response.json()

        if not (isinstance(data, list) and len(data) >= 2):
            return []

        meta, asset_ctxs = data[0], data[1]
        if not isinstance(meta, dict) or not isinstance(asset_ctxs, list):
            return []

        universe = meta.get("universe", []) or []
        symbol_filter = {i.external_symbol for i in instruments} if instruments else None

        snapshots: list[FundingSnapshot] = []
        for item, ctx in zip(universe, asset_ctxs):
            if not isinstance(item, dict) or not isinstance(ctx, dict):
                continue
            symbol = str(item.get("name") or "").strip()
            if not symbol:
                continue
            if symbol_filter is not None and symbol not in symbol_filter:
                continue

            funding_rate_raw = _decimal_or_none(ctx.get("funding"))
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
                    funding_time=datetime.now(timezone.utc),
                    mark_price=_decimal_or_none(ctx.get("markPx")),
                    index_price=_decimal_or_none(ctx.get("oraclePx")),
                    open_interest=_decimal_or_none(ctx.get("openInterest")),
                    raw_payload=ctx,
                )
            )

        return snapshots


def _decimal_or_none(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _is_tradfi_symbol(symbol: str) -> bool:
    upper = symbol.upper()
    tradfi_hints = ("SPX", "NDX", "DJI", "GOLD", "OIL", "EUR", "JPY", "GBP")
    return any(hint in upper for hint in tradfi_hints)
