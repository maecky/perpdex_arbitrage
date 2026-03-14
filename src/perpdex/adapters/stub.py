from __future__ import annotations

from perpdex.adapters.base import ExchangeAdapter
from perpdex.domain.models import FundingSnapshot, Instrument


class StubAdapter(ExchangeAdapter):
    def __init__(self, name: str):
        self.name = name

    async def fetch_instruments(self) -> list[Instrument]:
        return []

    async def fetch_funding_rates(
        self, instruments: list[Instrument] | None = None
    ) -> list[FundingSnapshot]:
        return []
