from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from perpdex.api.main import app


@pytest.fixture
async def api_client(migrated_database):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


@pytest.mark.asyncio
async def test__health_endpoint__returns_ok(api_client):
    response = await api_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test__api_endpoints__return_seeded_exchange_instrument_and_funding_data(
    api_client,
    seeded_market_data,
):
    exchanges_response = await api_client.get("/exchanges")
    instruments_response = await api_client.get("/instruments", params={"exchange": "hyperliquid"})
    latest_response = await api_client.get(
        "/funding/latest",
        params={"exchange": "hyperliquid", "symbol": "BTC"},
    )
    history_response = await api_client.get(
        "/funding/history",
        params={"exchange": "hyperliquid", "symbol": "BTC", "limit": 10},
    )

    assert exchanges_response.status_code == 200
    assert [row["code"] for row in exchanges_response.json()] == ["hyperliquid", "nado"]

    assert instruments_response.status_code == 200
    assert [row["external_symbol"] for row in instruments_response.json()] == ["BTC-PERP"]

    assert latest_response.status_code == 200
    latest_payload = latest_response.json()
    assert len(latest_payload) == 1
    assert latest_payload[0]["symbol"] == "BTC"
    assert latest_payload[0]["funding_rate"] == "0.002000000000000000"
    assert latest_payload[0]["funding_rate_raw"] == "0.002000000000000000"
    assert latest_payload[0]["funding_interval_hours"] == 1
    assert latest_payload[0]["funding_interval_seconds"] == 3600

    assert history_response.status_code == 200
    history_payload = history_response.json()
    assert [row["funding_rate"] for row in history_payload] == [
        "0.002000000000000000",
        "0.001000000000000000",
    ]
