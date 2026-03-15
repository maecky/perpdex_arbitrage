from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from perpdex.adapters.base import ExchangeAdapter
from perpdex.adapters.edgex import EdgeXAdapter, _base_from_symbol as edgex_base_from_symbol
from perpdex.adapters.edgex import _coerce_str as edgex_coerce_str
from perpdex.adapters.edgex import _datetime_or_none as edgex_datetime_or_none
from perpdex.adapters.edgex import _decimal_or_none as edgex_decimal_or_none
from perpdex.adapters.edgex import _is_tradfi_symbol as edgex_is_tradfi_symbol
from perpdex.adapters import edgex as edgex_module
from perpdex.adapters import extended as extended_module
from perpdex.adapters import hyperliquid as hyperliquid_module
from perpdex.adapters import nado as nado_module
from perpdex.adapters import paradex as paradex_module
from perpdex.adapters import variational as variational_module
from perpdex.adapters.extended import ExtendedAdapter
from perpdex.adapters.hyperliquid import HyperliquidAdapter
from perpdex.adapters.nado import NadoAdapter
from perpdex.adapters.paradex import ParadexAdapter
from perpdex.adapters.stub import StubAdapter
from perpdex.adapters.variational import VariationalAdapter
from perpdex.domain.models import FundingSnapshot, Instrument


class FakeResponse:
    def __init__(self, payload, should_raise: bool = False):
        self._payload = payload
        self._should_raise = should_raise

    def raise_for_status(self):
        if self._should_raise:
            raise RuntimeError("http error")

    def json(self):
        return self._payload


class FakeAsyncClient:
    def __init__(
        self, *, get_responses=None, post_responses=None, get_exc: Exception | None = None
    ):
        self.get_responses = list(get_responses or [])
        self.post_responses = list(post_responses or [])
        self.get_exc = get_exc
        self.get_calls = []
        self.post_calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None

    async def get(self, url, **kwargs):
        self.get_calls.append((url, kwargs))
        if self.get_exc is not None:
            raise self.get_exc
        return self.get_responses.pop(0)

    async def post(self, url, **kwargs):
        self.post_calls.append((url, kwargs))
        return self.post_responses.pop(0)


def _instrument(symbol: str) -> Instrument:
    return Instrument(exchange="test", external_symbol=symbol, normalized_symbol=symbol)


def test__exchange_adapter__cannot_be_instantiated():
    with pytest.raises(TypeError):
        ExchangeAdapter()


@pytest.mark.asyncio
async def test__stub_adapter__returns_empty_lists():
    adapter = StubAdapter("stub")

    assert await adapter.fetch_instruments() == []
    assert await adapter.fetch_funding_rates([]) == []


@pytest.mark.asyncio
async def test__hyperliquid_adapter__builds_instruments_and_snapshots(monkeypatch):
    fake_client = FakeAsyncClient(
        post_responses=[
            FakeResponse([{"universe": [{"name": "BTC"}, {"name": "SPX"}]}]),
            FakeResponse(
                [
                    {"universe": [{"name": "BTC"}, {"name": "ETH"}]},
                    [
                        {
                            "funding": "0.001",
                            "markPx": "100",
                            "oraclePx": "99",
                            "openInterest": "12",
                        },
                        {"funding": None, "markPx": "50"},
                    ],
                ]
            ),
        ]
    )
    monkeypatch.setattr(hyperliquid_module.httpx, "AsyncClient", lambda **kwargs: fake_client)
    adapter = HyperliquidAdapter()

    instruments = await adapter.fetch_instruments()
    snapshots = await adapter.fetch_funding_rates(
        [Instrument(exchange="hyperliquid", external_symbol="BTC", normalized_symbol="BTC")]
    )

    assert [item.external_symbol for item in instruments] == ["BTC", "SPX"]
    assert instruments[1].is_tradfi is True
    assert len(snapshots) == 1
    assert snapshots[0].symbol == "BTC"
    assert snapshots[0].funding_rate == Decimal("0.001")
    assert snapshots[0].funding_rate_raw == Decimal("0.001")
    assert snapshots[0].funding_interval_hours == 1
    assert snapshots[0].funding_interval_seconds == 3600


@pytest.mark.asyncio
async def test__hyperliquid_adapter__handles_invalid_payload_shapes(monkeypatch):
    fake_client = FakeAsyncClient(
        post_responses=[
            FakeResponse({"unexpected": True}),
            FakeResponse([{}, {}]),
            FakeResponse([{"universe": ["bad"]}, "bad"]),
        ]
    )
    monkeypatch.setattr(hyperliquid_module.httpx, "AsyncClient", lambda **kwargs: fake_client)
    adapter = HyperliquidAdapter()

    assert await adapter.fetch_instruments() == []
    assert await adapter.fetch_funding_rates() == []
    assert await adapter.fetch_funding_rates() == []


def test__hyperliquid_helpers__coerce_values_and_detect_tradfi():
    assert hyperliquid_module._decimal_or_none("1.23") == Decimal("1.23")
    assert hyperliquid_module._decimal_or_none("bad") is None
    assert hyperliquid_module._is_tradfi_symbol("spx") is True
    assert hyperliquid_module._is_tradfi_symbol("btc") is False


@pytest.mark.asyncio
async def test__extended_adapter__maps_markets_and_handles_errors(monkeypatch):
    stats = SimpleNamespace(
        funding_rate="0.001",
        mark_price="100",
        index_price="99",
        open_interest="5",
    )
    market = SimpleNamespace(
        name="BTC-USD",
        asset_name="BTC",
        collateral_asset_name="USD",
        active=True,
        market_stats=stats,
        model_dump=lambda mode="json": {"name": "BTC-USD"},
    )
    adapter = ExtendedAdapter()
    monkeypatch.setattr(adapter, "_get_markets", lambda: asyncio.sleep(0, result=[market]))

    instruments = await adapter.fetch_instruments()
    snapshots = await adapter.fetch_funding_rates(
        [Instrument(exchange="extended", external_symbol="BTC-USD", normalized_symbol="BTC")]
    )

    assert instruments[0].normalized_symbol == "BTC"
    assert snapshots[0].funding_rate == Decimal("0.001")
    assert snapshots[0].funding_rate_raw == Decimal("0.001")
    assert snapshots[0].funding_interval_hours == 1
    assert snapshots[0].funding_interval_seconds == 3600
    assert snapshots[0].mark_price == Decimal("100")

    class FakeClient:
        def __init__(self, config):
            self.markets_info = SimpleNamespace(get_markets=self._get_markets)

        async def _get_markets(self):
            raise RuntimeError("boom")

        async def close(self):
            return None

    monkeypatch.setattr(extended_module, "PerpetualTradingClient", FakeClient)

    assert await ExtendedAdapter()._get_markets() == []
    assert extended_module._base_from_symbol("ETHUSDT") == "ETH"
    assert extended_module._decimal_or_none(3) == Decimal("3")
    assert extended_module._is_tradfi_symbol("SPX-USD") is True
    assert extended_module._is_tradfi_symbol("BTC-USD") is False


@pytest.mark.asyncio
async def test__extended_adapter__skips_markets_without_funding_and_filters(monkeypatch):
    stats = SimpleNamespace(
        funding_rate=None, mark_price=None, index_price=None, open_interest=None
    )
    market = SimpleNamespace(
        name="BTC-USD",
        asset_name=None,
        collateral_asset_name=None,
        active=False,
        market_stats=stats,
        model_dump=lambda mode="json": {"name": "BTC-USD"},
    )
    adapter = ExtendedAdapter()
    monkeypatch.setattr(adapter, "_get_markets", lambda: asyncio.sleep(0, result=[market]))

    instruments = await adapter.fetch_instruments()
    snapshots = await adapter.fetch_funding_rates(
        [Instrument(exchange="extended", external_symbol="ETH-USD", normalized_symbol="ETH")]
    )

    assert instruments[0].base_asset == "BTC"
    assert instruments[0].quote_asset == "USD"
    assert instruments[0].active is False
    assert snapshots == []


@pytest.mark.asyncio
async def test__paradex_adapter__maps_market_and_funding_rows(monkeypatch):
    adapter = ParadexAdapter()
    monkeypatch.setattr(
        adapter,
        "_fetch_markets",
        lambda: asyncio.sleep(
            0,
            result=[
                {
                    "symbol": "BTC-USD-PERP",
                    "market_type": "perp",
                    "base_currency": "BTC",
                    "quote_currency": "USD",
                    "active": True,
                }
            ],
        ),
    )
    monkeypatch.setattr(
        adapter,
        "_fetch_funding_rows",
        lambda symbol: asyncio.sleep(
            0,
            result=[
                {
                    "funding_rate": "0.01",
                    "funding_time": "2024-01-01T00:00:00Z",
                    "mark_price": "100",
                    "oracle_price": "99",
                }
            ],
        ),
    )

    instruments = await adapter.fetch_instruments()
    snapshots = await adapter.fetch_funding_rates(instruments)

    assert instruments[0].normalized_symbol == "BTC"
    assert snapshots[0].funding_rate == Decimal("0.00125")
    assert snapshots[0].funding_rate_raw == Decimal("0.01")
    assert snapshots[0].funding_interval_hours == 8
    assert snapshots[0].funding_interval_seconds == 28800


@pytest.mark.asyncio
async def test__paradex_adapter__fetches_symbols_when_instruments_missing(monkeypatch):
    adapter = ParadexAdapter()
    monkeypatch.setattr(
        adapter,
        "fetch_instruments",
        lambda: asyncio.sleep(
            0,
            result=[
                Instrument(
                    exchange="paradex", external_symbol="BTC-USD-PERP", normalized_symbol="BTC"
                )
            ],
        ),
    )
    monkeypatch.setattr(
        adapter,
        "_fetch_funding_rows",
        lambda symbol: asyncio.sleep(
            0, result=[{"rate": "0.03", "created_at": "2024-01-01T00:00:00"}]
        ),
    )

    snapshots = await adapter.fetch_funding_rates()

    assert snapshots[0].funding_rate == Decimal("0.00375")
    assert snapshots[0].funding_rate_raw == Decimal("0.03")
    assert snapshots[0].funding_interval_seconds == 28800
    assert snapshots[0].funding_time.tzinfo == timezone.utc


@pytest.mark.asyncio
async def test__paradex_sdk_helpers__cover_sorting_and_close(monkeypatch):
    class FakeParadexClient:
        def __init__(self, env):
            self.api_client = SimpleNamespace(
                fetch_markets=lambda: {"results": [{"symbol": "BTC-USD"}]},
                fetch_funding_data=lambda params: {
                    "results": [
                        {"timestamp": "2024-01-01T00:00:00Z", "fundingRate": "0.1"},
                        {"timestamp": "2023-01-01T00:00:00Z", "fundingRate": "0.2"},
                        "bad",
                    ]
                },
            )
            self.closed = False

        async def close(self):
            self.closed = True

    monkeypatch.setattr(paradex_module, "Paradex", FakeParadexClient)
    adapter = ParadexAdapter()

    markets = await adapter._fetch_markets()
    rows = await adapter._fetch_funding_rows("BTC-USD")

    assert markets == [{"symbol": "BTC-USD"}]
    assert rows[0]["timestamp"] == "2024-01-01T00:00:00Z"
    assert paradex_module._coerce_str("  x ") == "x"
    assert paradex_module._base_from_symbol("ETHUSDT") == "ETH"
    assert paradex_module._decimal_or_none("bad") is None
    assert paradex_module._datetime_or_none(1704067200000).tzinfo == timezone.utc
    assert paradex_module._sort_key(None) == 0.0
    assert paradex_module._is_tradfi_symbol("EUR-USD", None) is True

    class FakeSyncClose:
        def close(self):
            return None

    await paradex_module._close_client(FakeSyncClose())


@pytest.mark.asyncio
async def test__paradex_sdk_helpers__cover_error_paths(monkeypatch):
    class ErrorParadexClient:
        def __init__(self, env):
            self.api_client = SimpleNamespace(
                fetch_markets=lambda: (_ for _ in ()).throw(RuntimeError("markets fail")),
                fetch_funding_data=lambda params: (_ for _ in ()).throw(
                    RuntimeError("funding fail")
                ),
            )

        async def close(self):
            return None

    monkeypatch.setattr(paradex_module, "Paradex", ErrorParadexClient)
    adapter = ParadexAdapter()

    assert await adapter._fetch_markets() == []
    assert await adapter._fetch_funding_rows("BTC-USD") == []
    assert paradex_module._datetime_or_none("not-a-date") is None
    assert paradex_module._is_tradfi_symbol("BTC", "INDEX") is True


@pytest.mark.asyncio
async def test__nado_adapter__maps_pairs_snapshots_and_errors(monkeypatch):
    adapter = NadoAdapter()
    monkeypatch.setattr(
        adapter,
        "_get_pairs",
        lambda: asyncio.sleep(
            0,
            result=[
                {"ticker_id": "BTC-USD", "base": "BTC-PERP", "quote": "USD", "product_id": 7},
                {"ticker_id": "SPX-USD", "base": "SPX-PERP", "quote": "USD", "product_id": 8},
            ],
        ),
    )
    fake_client = FakeAsyncClient(
        post_responses=[
            FakeResponse(
                {
                    "a": {
                        "product_id": 7,
                        "funding_rate_x18": "1000000000000000",
                        "update_time": "2024-01-01T00:00:00Z",
                    },
                    "b": {"product_id": 8, "funding_rate_x18": None},
                }
            )
        ]
    )
    monkeypatch.setattr(nado_module.httpx, "AsyncClient", lambda **kwargs: fake_client)

    instruments = await adapter.fetch_instruments()
    snapshots = await adapter.fetch_funding_rates([_instrument("BTC-USD")])

    assert [item.external_symbol for item in instruments] == ["BTC-USD", "SPX-USD"]
    assert instruments[1].is_tradfi is True
    assert snapshots[0].funding_rate == Decimal("0.001") / Decimal("24")
    assert snapshots[0].funding_rate_raw == Decimal("0.001")
    assert snapshots[0].funding_interval_seconds == 86400
    assert snapshots[0].funding_interval_hours == 24

    error_client = FakeAsyncClient(get_exc=RuntimeError("boom"))
    monkeypatch.setattr(nado_module.httpx, "AsyncClient", lambda **kwargs: error_client)
    assert await NadoAdapter()._get_pairs() is None
    assert nado_module._coerce_str(" x ") == "x"
    assert nado_module._datetime_or_none("1704067200").tzinfo == timezone.utc
    assert nado_module._funding_rate_from_x18("bad") is None
    assert nado_module._is_tradfi_symbol("GOLD-USD") is True


@pytest.mark.asyncio
async def test__nado_adapter__covers_empty_and_invalid_branches(monkeypatch):
    adapter = NadoAdapter()
    monkeypatch.setattr(adapter, "_get_pairs", lambda: asyncio.sleep(0, result={"bad": True}))
    assert await adapter.fetch_instruments() == []
    assert await adapter.fetch_funding_rates() == []

    monkeypatch.setattr(
        adapter,
        "_get_pairs",
        lambda: asyncio.sleep(
            0,
            result=[
                "bad",
                {"ticker_id": "ETH-USD", "base": "ETH-SPOT", "quote": "USD", "product_id": 1},
                {"ticker_id": None, "base": "ETH-PERP", "quote": "USD", "product_id": 2},
            ],
        ),
    )
    assert await adapter.fetch_instruments() == []
    assert await adapter.fetch_funding_rates() == []

    bad_post_client = FakeAsyncClient(post_responses=[FakeResponse([], should_raise=False)])
    monkeypatch.setattr(nado_module.httpx, "AsyncClient", lambda **kwargs: bad_post_client)
    monkeypatch.setattr(
        adapter,
        "_get_pairs",
        lambda: asyncio.sleep(
            0,
            result=[{"ticker_id": "ETH-USD", "base": "ETH-PERP", "quote": "USD", "product_id": 2}],
        ),
    )
    assert await adapter.fetch_funding_rates() == []
    assert nado_module._datetime_or_none("") is None
    assert nado_module._datetime_or_none("bad") is None
    assert nado_module._datetime_or_none(datetime(2024, 1, 1)).tzinfo == timezone.utc
    assert nado_module._funding_rate_from_x18(None) is None
    assert nado_module._is_tradfi_symbol("BTC-USD") is False


@pytest.mark.asyncio
async def test__edgex_adapter__maps_metadata_and_funding(monkeypatch):
    adapter = EdgeXAdapter()
    monkeypatch.setattr(
        adapter,
        "_get",
        lambda path, operation: asyncio.sleep(
            0,
            result={
                "data": {
                    "coinList": [
                        {"coinId": 1, "coinName": "BTC"},
                        {"coinId": 2, "coinName": "USD"},
                    ],
                    "contractList": [
                        {
                            "contractName": "BTC-PERP",
                            "contractId": "123",
                            "baseCoinId": 1,
                            "quoteCoinId": 2,
                            "isStock": False,
                            "enableDisplay": True,
                            "enableTrade": True,
                        },
                        {
                            "contractName": "SPX-PERP",
                            "contractId": "456",
                            "isStock": True,
                        },
                    ],
                }
            },
        ),
    )
    monkeypatch.setattr(
        adapter,
        "_fetch_contract_funding",
        lambda client, symbol, contract_id: asyncio.sleep(
            0,
            result=FundingSnapshot(exchange="edgex", symbol=symbol, funding_rate=Decimal("0.01")),
        ),
    )

    instruments = await adapter.fetch_instruments()
    snapshots = await adapter.fetch_funding_rates(
        [Instrument(exchange="edgex", external_symbol="BTC-PERP", normalized_symbol="BTC")]
    )

    assert instruments[0].base_asset == "BTC"
    assert instruments[1].category == "equity"
    assert [snap.symbol for snap in snapshots] == ["BTC-PERP"]


@pytest.mark.asyncio
async def test__edgex_adapter__covers_invalid_metadata_branches(monkeypatch):
    adapter = EdgeXAdapter()
    monkeypatch.setattr(adapter, "_get", lambda path, operation: asyncio.sleep(0, result=None))
    assert await adapter.fetch_instruments() == []
    assert await adapter.fetch_funding_rates() == []

    monkeypatch.setattr(
        adapter, "_get", lambda path, operation: asyncio.sleep(0, result={"data": []})
    )
    assert await adapter.fetch_instruments() == []
    assert await adapter.fetch_funding_rates() == []

    monkeypatch.setattr(
        adapter,
        "_get",
        lambda path, operation: asyncio.sleep(
            0,
            result={
                "data": {
                    "coinList": ["bad"],
                    "contractList": ["bad", {"contractName": "", "contractId": None}],
                }
            },
        ),
    )
    assert await adapter.fetch_instruments() == []
    assert await adapter.fetch_funding_rates() == []


@pytest.mark.asyncio
async def test__edgex_http_helpers__cover_error_and_parsing_paths(monkeypatch):
    fake_client = FakeAsyncClient(
        get_responses=[
            FakeResponse(
                {
                    "data": [
                        {
                            "fundingRate": "0.02",
                            "fundingRateIntervalMin": "240",
                            "fundingTimestamp": "1704067200000",
                            "markPrice": "10",
                            "indexPrice": "9",
                        }
                    ]
                }
            ),
            FakeResponse({"ok": True}),
            FakeResponse("bad"),
        ]
    )
    adapter = EdgeXAdapter()

    snapshot = await adapter._fetch_contract_funding(fake_client, "BTC-PERP", "1")
    assert snapshot is not None
    assert snapshot.funding_rate == Decimal("0.005")
    assert snapshot.funding_rate_raw == Decimal("0.02")
    assert snapshot.funding_interval_hours == 4
    assert snapshot.funding_interval_seconds == 14400

    monkeypatch.setattr(edgex_module.httpx, "AsyncClient", lambda **kwargs: fake_client)
    assert await adapter._get("/x", "op") == {"ok": True}
    assert await adapter._get("/x", "op") is None

    error_client = FakeAsyncClient(get_exc=RuntimeError("boom"))
    monkeypatch.setattr(edgex_module.httpx, "AsyncClient", lambda **kwargs: error_client)
    assert await adapter._get("/x", "op") is None
    assert edgex_coerce_str(" x ") == "x"
    assert edgex_base_from_symbol("ETHUSDT") == "ETH"
    assert edgex_decimal_or_none("bad") is None
    assert edgex_datetime_or_none("1704067200000").tzinfo == timezone.utc
    assert edgex_is_tradfi_symbol("FTSE-USD") is True


@pytest.mark.asyncio
async def test__edgex_http_helpers__cover_none_and_invalid_rows():
    adapter = EdgeXAdapter()
    none_client = FakeAsyncClient(get_responses=[FakeResponse({"data": []})])
    assert await adapter._fetch_contract_funding(none_client, "BTC-PERP", "1") is None

    wrong_shape_client = FakeAsyncClient(get_responses=[FakeResponse({"data": ["bad"]})])
    assert await adapter._fetch_contract_funding(wrong_shape_client, "BTC-PERP", "1") is None

    bad_rate_client = FakeAsyncClient(
        get_responses=[FakeResponse({"data": [{"fundingRate": None}]})]
    )
    assert await adapter._fetch_contract_funding(bad_rate_client, "BTC-PERP", "1") is None

    error_client = FakeAsyncClient(get_exc=RuntimeError("boom"))
    assert await adapter._fetch_contract_funding(error_client, "BTC-PERP", "1") is None
    assert edgex_coerce_str(None) is None
    assert edgex_base_from_symbol("BTC") == "BTC"
    assert edgex_decimal_or_none(None) is None
    assert edgex_datetime_or_none(None) is None
    assert edgex_datetime_or_none(datetime(2024, 1, 1)).tzinfo == timezone.utc
    assert edgex_datetime_or_none("bad") is None
    assert edgex_datetime_or_none("") is None
    assert edgex_module._funding_interval_hours("240") == 4
    assert edgex_module._funding_interval_seconds("240") == 14400
    assert edgex_is_tradfi_symbol("BTC-USD") is False


@pytest.mark.asyncio
async def test__variational_adapter__maps_stats_and_helper_functions(monkeypatch):
    adapter = VariationalAdapter()
    monkeypatch.setattr(
        adapter,
        "_fetch_stats",
        lambda operation: asyncio.sleep(
            0,
            result={
                "listings": [
                    {
                        "ticker": "BTC",
                        "name": "Bitcoin",
                        "funding_rate": "0.01",
                        "mark_price": "100",
                        "open_interest": {"long_open_interest": "2", "short_open_interest": "3"},
                        "quotes": {"updated_at": "2024-01-01T00:00:00Z"},
                    },
                    {"ticker": "SPX", "name": "S&P 500", "funding_rate": None},
                ]
            },
        ),
    )

    instruments = await adapter.fetch_instruments()
    snapshots = await adapter.fetch_funding_rates(
        [Instrument(exchange="variational", external_symbol="BTC", normalized_symbol="BTC")]
    )

    assert instruments[1].is_tradfi is True
    assert snapshots[0].funding_rate == Decimal("0.01") / Decimal("8760")
    assert snapshots[0].funding_rate_raw == Decimal("0.01")
    assert snapshots[0].funding_interval_hours == 1
    assert snapshots[0].funding_interval_seconds == 3600
    assert snapshots[0].open_interest == Decimal("5")
    assert variational_module._coerce_str(" y ") == "y"
    assert variational_module._decimal_or_none("bad") is None
    assert variational_module._datetime_or_none("2024-01-01T00:00:00Z").tzinfo == timezone.utc
    assert (
        variational_module._open_interest({"long_open_interest": "0", "short_open_interest": "0"})
        is None
    )
    assert variational_module._is_tradfi_symbol("GOLD", None) is True


@pytest.mark.asyncio
async def test__variational_fetch_stats__returns_none_on_http_error(monkeypatch):
    fake_client = FakeAsyncClient(get_exc=RuntimeError("boom"))
    monkeypatch.setattr(variational_module.httpx, "AsyncClient", lambda **kwargs: fake_client)

    assert await VariationalAdapter()._fetch_stats("fetch_instruments") is None


@pytest.mark.asyncio
async def test__variational_adapter__covers_invalid_listing_branches(monkeypatch):
    adapter = VariationalAdapter()
    monkeypatch.setattr(adapter, "_fetch_stats", lambda operation: asyncio.sleep(0, result=None))
    assert await adapter.fetch_instruments() == []
    assert await adapter.fetch_funding_rates() == []

    monkeypatch.setattr(
        adapter, "_fetch_stats", lambda operation: asyncio.sleep(0, result={"listings": {}})
    )
    assert await adapter.fetch_instruments() == []
    assert await adapter.fetch_funding_rates() == []

    monkeypatch.setattr(
        adapter,
        "_fetch_stats",
        lambda operation: asyncio.sleep(
            0,
            result={
                "listings": [
                    "bad",
                    {"ticker": "", "name": "X"},
                    {"ticker": "ETH", "funding_rate": None, "open_interest": "bad", "quotes": []},
                ]
            },
        ),
    )
    assert await adapter.fetch_instruments() == [
        Instrument(
            exchange="variational",
            external_symbol="ETH",
            normalized_symbol="ETH",
            base_asset="ETH",
            quote_asset="USD",
            category="perp",
            is_tradfi=False,
        )
    ]
    assert await adapter.fetch_funding_rates() == []
    assert variational_module._coerce_str(None) is None
    assert variational_module._datetime_or_none(None) is None
    assert variational_module._datetime_or_none(datetime(2024, 1, 1)).tzinfo == timezone.utc
    assert variational_module._datetime_or_none(1704067200000).tzinfo == timezone.utc
    assert variational_module._datetime_or_none("bad") is None
    assert variational_module._open_interest("bad") is None
    assert variational_module._funding_interval_seconds(14400) == 14400
    assert variational_module._is_tradfi_symbol("BTC", None) is False
