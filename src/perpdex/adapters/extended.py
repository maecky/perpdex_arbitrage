from __future__ import annotations

from decimal import Decimal
import logging

from x10.perpetual.configuration import MAINNET_CONFIG
from x10.perpetual.trading_client.trading_client import PerpetualTradingClient

from perpdex.adapters.base import ExchangeAdapter
from perpdex.domain.funding import (
    HOURLY_FUNDING_INTERVAL_HOURS,
    HOURLY_FUNDING_INTERVAL_SECONDS,
    normalize_funding_rate,
)
from perpdex.domain.models import FundingSnapshot, Instrument

logger = logging.getLogger(__name__)


class ExtendedAdapter(ExchangeAdapter):
    """Extended market-data adapter backed by the official X10 SDK."""

    name = "extended"
    funding_interval_hours = HOURLY_FUNDING_INTERVAL_HOURS
    funding_interval_seconds = HOURLY_FUNDING_INTERVAL_SECONDS

    async def fetch_instruments(self) -> list[Instrument]:
        markets = await self._get_markets() or []
        instruments: list[Instrument] = []

        for market in markets:
            normalized_symbol = _base_from_symbol(market.asset_name or market.name)
            instruments.append(
                Instrument(
                    exchange=self.name,
                    external_symbol=market.name,
                    normalized_symbol=normalized_symbol,
                    base_asset=market.asset_name or normalized_symbol,
                    quote_asset=market.collateral_asset_name or "USD",
                    category="perp",
                    is_tradfi=_is_tradfi_symbol(market.name, market.asset_name),
                    active=market.active,
                )
            )

        return instruments

    async def fetch_funding_rates(
        self, instruments: list[Instrument] | None = None
    ) -> list[FundingSnapshot]:
        markets = await self._get_markets() or []
        symbol_filter = {item.external_symbol for item in instruments} if instruments else None

        snapshots: list[FundingSnapshot] = []
        for market in markets:
            if symbol_filter is not None and market.name not in symbol_filter:
                continue

            stats = market.market_stats
            funding_rate_raw = _decimal_or_none(stats.funding_rate)
            if funding_rate_raw is None:
                continue

            snapshots.append(
                FundingSnapshot(
                    exchange=self.name,
                    symbol=market.name,
                    funding_rate=normalize_funding_rate(
                        funding_rate_raw, self.funding_interval_seconds
                    ),
                    funding_rate_raw=funding_rate_raw,
                    funding_interval_hours=self.funding_interval_hours,
                    funding_interval_seconds=self.funding_interval_seconds,
                    mark_price=_decimal_or_none(stats.mark_price),
                    index_price=_decimal_or_none(stats.index_price),
                    open_interest=_decimal_or_none(stats.open_interest),
                    raw_payload=market.model_dump(mode="json"),
                )
            )

        return snapshots

    async def _get_markets(self):
        client = PerpetualTradingClient(MAINNET_CONFIG)
        try:
            response = await client.markets_info.get_markets()
            return response.data
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Extended SDK market lookup failed; returning empty result. Details: %s",
                exc,
            )
            return []
        finally:
            await client.close()


def _base_from_symbol(symbol: str) -> str:
    upper = symbol.upper()
    for delim in ("-", "/", "_"):
        if delim in upper:
            return upper.split(delim, 1)[0]
    for suffix in ("PERP", "USD", "USDT"):
        if upper.endswith(suffix) and len(upper) > len(suffix):
            return upper[: -len(suffix)].rstrip("-_/")
    return upper


def _decimal_or_none(value: Decimal | str | int | float | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _is_tradfi_symbol(symbol: str, asset_name: str | None = None) -> bool:
    upper = f"{symbol} {asset_name or ''}".upper()
    hints = ("SPX", "NDX", "DJI", "DAX", "FTSE", "XAU", "GOLD", "WTI", "EUR", "JPY", "GBP")
    return any(hint in upper for hint in hints)
