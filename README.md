# PerpDex (Phase 1)

Phase 1 delivers a Python + Docker framework for:

- exchange adapter architecture (easy to extend)
- discovering all available symbols per enabled exchange
- fetching funding rates for all discovered symbols
- storing data in Postgres/TimescaleDB
- exposing frontend-ready REST APIs

## Current scope

Implemented as a production-ready scaffold with concrete ingestion flow and storage.

Adapters included:

- Extended (SDK-oriented scaffold)
- Paradex (SDK-oriented scaffold)
- Hyperliquid (HTTP implementation for symbol + funding ingestion)
- EdgeX (SDK-oriented scaffold)
- Nado (SDK-oriented scaffold; API v2 preference)
- Variational (API-doc oriented scaffold)

> Some exchanges require auth, private SDK setup, or endpoint finalization. The framework is wired so each adapter can be completed independently without changing core ingestion or API code.

## Quickstart

1. Copy env file

```bash
cp .env.example .env
```

2. Start stack

```bash
docker compose up --build
```

3. API examples

- `GET http://localhost:8000/health`
- `GET http://localhost:8000/exchanges`
- `GET http://localhost:8000/instruments?exchange=hyperliquid`
- `GET http://localhost:8000/funding/latest?exchange=hyperliquid`
- `GET http://localhost:8000/funding/history?symbol=BTC&exchange=hyperliquid&limit=100`

## Local (without Docker)

```bash
uv sync
uv run python -m apps.ingestor.main
uv run uvicorn apps.api.main:app --reload --host 0.0.0.0 --port 8000
```

## Structure

```text
apps/
  api/main.py
  ingestor/main.py
src/perpdex/
  adapters/
  api/
  db/
  domain/
  ingestion/
  config.py
migrations/
  001_init.sql
docker-compose.yml
Dockerfile.api
Dockerfile.ingestor
```

## Extending the framework

See `docs/EXTENDING.md` for a step-by-step guide on:

- adding new exchange adapters
- supporting tradfi/non-crypto categories
- validating new adapters with API + DB checks
