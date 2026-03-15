from __future__ import annotations

from decimal import Decimal


HOURLY_FUNDING_INTERVAL_HOURS = 1
HOURLY_FUNDING_INTERVAL_SECONDS = 3600


def normalize_funding_rate(rate: Decimal, interval_seconds: int) -> Decimal:
    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be positive")
    return rate * Decimal(HOURLY_FUNDING_INTERVAL_SECONDS) / Decimal(interval_seconds)


def annualize_hourly_funding_rate(rate: Decimal) -> Decimal:
    base = Decimal("1") + rate
    if base <= 0:
        return Decimal("-1")
    return (base ** (24 * 365)) - Decimal("1")
