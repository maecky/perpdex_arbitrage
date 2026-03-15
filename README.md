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

- Extended (official SDK implementation for symbol + funding ingestion)
- Paradex (public REST implementation with graceful fallback)
- Hyperliquid (HTTP implementation for symbol + funding ingestion)
- EdgeX (public REST implementation with graceful fallback)
- Nado (public REST implementation with API v2-first fallback)
- Variational (public REST implementation with graceful fallback)

> Some exchanges require auth, private SDK setup, or endpoint finalization. Adapters now degrade gracefully (warning + empty results) when public endpoints are unavailable, so one venue does not break the ingestion cycle.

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
uv run python -m perpdex.ingestor.main
uv run uvicorn perpdex.api.main:app --reload --host 0.0.0.0 --port 8000
```

## Tests

Docker:

```bash
docker compose run --build --rm test
```

This runs unit, integration, and API tests with coverage enforcement (`80%` minimum).
Coverage is measured against the full `perpdex` package. The latest verified Docker run completed with `58` passing tests and about `95%` package coverage.

## Structure

```text
src/perpdex/
  api/main.py
  ingestor/main.py
  adapters/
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
