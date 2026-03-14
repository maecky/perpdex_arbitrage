from __future__ import annotations

from abc import ABC, abstractmethod

from perpdex.domain.models import FundingSnapshot, Instrument


class ExchangeAdapter(ABC):
    name: str

    @abstractmethod
    async def fetch_instruments(self) -> list[Instrument]:
        """Fetch all available symbols/instruments from venue."""

    @abstractmethod
    async def fetch_funding_rates(
        self, instruments: list[Instrument] | None = None
    ) -> list[FundingSnapshot]:
        """Fetch funding rates for provided or all available symbols."""
