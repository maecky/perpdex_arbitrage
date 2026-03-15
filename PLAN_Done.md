# PerpDex Project Plan

## Goal

Build a flexible, extensible, Dockerized Python framework to monitor:

- funding rates across multiple DEXes/CEXes
- real-time bid/ask quotes, preferably via websockets
- normalized market data and health metrics
- historical time-series data in Postgres + TimescaleDB

The system should expose APIs for a frontend and use architectural patterns that make adding new exchanges straightforward.

## Phase 1 Scope Refinement

The first implementation step should focus on:

- building the framework foundations
- discovering **all available symbols** per supported venue
- fetching and storing **funding rates for all available symbols**
- including non-crypto / **tradfi-style instruments where available on the target venues**

Phase 1 intentionally prioritizes funding-rate ingestion and symbol coverage over full quote streaming and opportunity analytics.

### Phase 1 deliverables

- [x] project scaffold and Dockerized runtime
- [x] exchange adapter base classes and registry
- [x] instrument discovery pipeline
- [x] funding-rate snapshot ingestion pipeline
- [x] normalized storage schema for exchanges, instruments, and funding snapshots
- [x] REST API endpoints for latest and historical funding data


### Deferred to later phases

- [ ] top-of-book / order book websocket ingestion across all venues
- [ ] spread comparison and opportunity engine
- [ ] live websocket APIs for frontend dashboards
- [ ] advanced strategy analytics and fee-aware ranking

## MVP Exchange Scope

The initial exchange set for the framework is:

- Extended
- Paradex
- Variational
- Edge
- Nado
- Hyperliquid

### Exchange-specific implementation notes

- **Extended**: use the official Python SDK for integration where applicable:
  - `https://github.com/x10xchange/python_sdk/blob/starknet/README.md`
  - Prefer the SDK over direct raw API wiring for authentication, market access, and exchange-specific protocol handling.
  - Reference documentation:
    - Public websocket: `https://api.docs.extended.exchange/#public-websocket-streams`
    - Private websocket: `https://api.docs.extended.exchange/#private-websocket-streams`
    - Public REST: `https://api.docs.extended.exchange/#public-rest-api`
    - Private REST: `https://api.docs.extended.exchange/#private-rest-api`
- **Paradex**: use the official Paradex Python SDK where applicable:
  - `https://github.com/tradeparadex/paradex-py`
  - Prefer the SDK over lower-level direct integration when it cleanly exposes market data and exchange functionality needed by the adapter.
  - Reference documentation:
    - Websocket docs: `https://docs.paradex.trade/ws/general-information`
    - REST docs: `https://docs.paradex.trade/api/general-information`
- **Hyperliquid**: use the official Hyperliquid Python SDK where applicable:
  - `https://github.com/hyperliquid-dex/hyperliquid-python-sdk`
  - Prefer the SDK when it provides clean access to market data, subscriptions, and exchange-specific request formatting.
  - Reference documentation:
    - API docs: `https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api`
- **EdgeX**: use the official EdgeX Python SDK where applicable:
  - `https://github.com/edgex-Tech/edgex-python-sdk/tree/main`
  - Prefer the SDK when it supports the required public/private API access patterns and websocket usage cleanly.
  - Reference documentation:
    - API docs: `https://edgex-1.gitbook.io/edgeX-documentation/api`
    - Public API: `https://edgex-1.gitbook.io/edgeX-documentation/api/public-api`
    - Private API: `https://edgex-1.gitbook.io/edgeX-documentation/api/private-api`
    - Websocket API: `https://edgex-1.gitbook.io/edgeX-documentation/api/websocket-api`
- **Nado**: use the official Nado Python SDK where applicable:
  - `https://nadohq.github.io/nado-python-sdk/index.html`
  - Prefer API v2 where applicable, while keeping the adapter flexible enough to fall back to older endpoints if some required market-data features are not yet covered in v2.
  - Reference documentation:
    - API docs: `https://docs.nado.xyz/developer-resources/api`
    - API v2 docs: `https://docs.nado.xyz/developer-resources/api/v2`
    - Websocket / gateway docs: `https://docs.nado.xyz/developer-resources/api/gateway`
- **Variational**:
  - Reference documentation:
    - API docs: `https://docs.variational.io/technical-documentation/api`
  - If no mature official SDK is preferred for the required ingestion paths, implement the adapter directly against the documented API while preserving the same adapter contract as the SDK-backed exchanges.

## Architecture Overview

### Core Services

#### 1. Ingestor Service

- Maintains websocket connections where available
- Falls back to REST polling for funding, mark/index, or instrument data when required
- Normalizes exchange-specific payloads into a shared internal schema
- Publishes normalized events internally and persists them

#### 2. Storage Layer

- Persists quotes, funding snapshots, instruments, and exchange metadata
- Uses Postgres + TimescaleDB hypertables
- Supports retention and compression policies for efficient long-term storage

#### 3. API Service

- Python API service using FastAPI
- Exposes endpoints for frontend dashboards and analytics consumers
- Serves latest state, historical data, and operational health

#### 4. Strategy / Analytics Service

- Computes derived opportunities such as:
  - perp-perp funding divergence
  - short-perp / long-spot carry
  - estimated net basis after fees
  - rolling funding PnL estimates
- Can start as an internal application module and later be split into its own service

## Architectural Pattern

Use a **Ports and Adapters / Hexagonal Architecture** to keep exchange implementations isolated.

### Domain Layer

Exchange-independent models:

- `Instrument`
- `Quote`
- `FundingRateSnapshot`
- `OrderBookTop`
- `Opportunity`

### Ports / Interfaces

- `ExchangeAdapter`
- `FundingStreamPort`
- `QuoteStreamPort`
- `InstrumentDiscoveryPort`

### Adapters

Concrete exchange adapters live behind the interfaces, for example:

- `hyperliquid_adapter.py`
- `paradex_adapter.py`
- `variational_adapter.py`
- `extended_adapter.py`
- `edge_adapter.py`
- `nado_adapter.py`

### Application Services

- stream orchestration
- reconnect / retry / backoff handling
- normalization pipelines
- persistence coordination
- health monitoring

This approach allows each new exchange to implement a clear contract without impacting the rest of the system.

## Suggested Python Stack

- FastAPI
- Pydantic v2
- SQLAlchemy 2.0
- asyncpg
- TimescaleDB
- websockets and/or aiohttp
- httpx
- APScheduler or async background jobs
- structured logging
- `uv` for dependency management

## Data Model

### Core Tables

#### `exchanges`

- `id`
- `code`
- `name`
- `type` (`dex` / `cex`)
- `status`

#### `instruments`

- `id`
- `exchange_id`
- `external_symbol`
- `normalized_symbol`
- `base_asset`
- `quote_asset`
- `contract_type`
- `tick_size`
- `lot_size`
- `active`

#### `funding_rate_snapshots`

- `ts`
- `exchange_id`
- `instrument_id`
- `funding_rate`
- `funding_time`
- `mark_price`
- `index_price`
- `open_interest`
- `raw_payload`

#### `top_of_book_quotes`

- `ts`
- `exchange_id`
- `instrument_id`
- `bid_px`
- `bid_sz`
- `ask_px`
- `ask_sz`
- `mid_px`
- `spread_bps`
- `raw_payload`

#### `instrument_mappings`

- maps exchange-specific symbols to canonical instrument identities

#### `exchange_connection_health`

- `ts`
- `exchange_id`
- `channel`
- `status`
- `latency_ms`
- `reconnect_count`
- `message_rate`

### Derived / Optional Tables

#### `opportunity_snapshots`

- `ts`
- `canonical_symbol`
- `strategy_type`
- `leg_1_exchange`
- `leg_2_exchange`
- `gross_edge_bps`
- `est_fee_bps`
- `est_net_edge_bps`
- `metadata`

#### `funding_rate_ohlc`

- continuous aggregates for charting and downsampled analysis

#### `quote_spread_aggregates`

- aggregated spread and liquidity snapshots by interval

## API Surface

### REST Endpoints

- `GET /health`
- `GET /exchanges`
- `GET /instruments`
- `GET /quotes/latest?symbol=BTC-PERP`
- `GET /quotes/history?...`
- `GET /funding/latest`
- `GET /funding/history`
- `GET /opportunities?strategy=carry|funding-arb|basis`
- `GET /spreads/compare?...`

### Websocket Endpoints

- `WS /ws/quotes`
- `WS /ws/funding`
- `WS /ws/opportunities`

## Proposed Project Structure

```text
src/perpdex/
  api/
  ingestor/
  domain/
  application/
  adapters/
    exchanges/
  db/
migrations/
docker-compose.yml
Dockerfile.api
Dockerfile.ingestor
```

## Dockerized Services

- `timescaledb`
- `api`
- `ingestor`

Optional later:

- `redis` for pub/sub, caching, or fan-out

## Implementation Plan for Act Mode

- [x] Scaffold the Python project structure, dependency management, and development tooling
- [x] Implement domain models and exchange adapter interfaces focused first on instrument discovery and funding-rate ingestion
- [x] Set up FastAPI, SQLAlchemy, and TimescaleDB integration
- [x] Add database migrations for exchanges, instruments, funding snapshots, and ingestion health
- [x] Build a generic ingestion framework with retries, backoff, heartbeats, and scheduled symbol discovery
- [x] Add Phase 1 adapter modules for Extended, Paradex, Variational, EdgeX, Nado, and Hyperliquid to fetch all available symbols and funding rates
- [x] Include tradfi-style / non-crypto symbols where supported by each venue
- [x] Expose frontend-ready REST APIs for latest and historical funding data
- [x] Add Dockerfiles and Docker Compose for local deployment
- [x] Add Docker-based unit, integration, and API regression tests with full-package coverage measurement
- [x] Include extension examples and documentation for adding new exchanges and new asset classes

## Current Status

Phase 1 is implemented as a funding-ingestion framework:

- all six target exchange adapters are present
- instrument discovery and funding ingestion run through a shared retry/cache pipeline
- funding snapshots, instruments, exchanges, and health events persist in TimescaleDB
- REST APIs expose exchange, instrument, and funding history/latest views
- Dockerized regression tests run with whole-package coverage measurement

## Next Phase Priorities

- [ ] Stabilize adapter behavior against live venue API drift and replace graceful fallbacks with stronger venue-specific validation where possible
- [ ] Add quote / top-of-book ingestion and storage (`top_of_book_quotes`)
- [ ] Expose quote history/latest APIs and websocket feeds for frontend dashboards
- [ ] Add retention/compression policies and continuous aggregates for TimescaleDB
- [ ] Add operational metrics and alerting around adapter failures, stale funding data, and ingestion lag
- [ ] Build spread/opportunity computation on top of funding and quote data

## Progress Checklist

### Planning

- [x] Review the request and identify key architecture goals
- [x] Confirm MVP exchange scope and integration priorities
- [x] Propose the system architecture, data model, and extensibility patterns
- [x] Outline the Dockerized project structure, services, and implementation plan
- [x] Save the agreed plan into the project folder
- [x] Capture exchange-specific implementation notes for the plan
- [x] Refine the saved plan to prioritize Phase 1 framework basics and funding-rate ingestion for all available symbols

### Phase 1 Execution

- [x] Scaffold the Python project structure, dependency management, and development tooling
- [x] Implement domain models and exchange adapter interfaces focused first on instrument discovery and funding-rate ingestion
- [x] Set up FastAPI, SQLAlchemy, and TimescaleDB integration
- [x] Add database migrations for exchanges, instruments, funding snapshots, and ingestion health
- [x] Build a generic ingestion framework with retries, backoff, heartbeats, and scheduled symbol discovery
- [x] Add Phase 1 adapter modules for Extended, Paradex, Variational, EdgeX, Nado, and Hyperliquid to fetch all available symbols and funding rates
- [x] Ensure adapters include tradfi-style / non-crypto symbols where supported by each venue
- [x] Expose frontend-ready REST APIs for latest and historical funding data
- [x] Add Dockerfiles and Docker Compose for local deployment
- [x] Add Docker-based unit, integration, and API regression tests with full-package coverage measurement
- [x] Include extension examples and documentation for adding new exchanges and new asset classes

## Notes / Assumptions

- Some exchanges may have incomplete, private, or evolving APIs
- For **Extended**, prefer the official Python SDK instead of implementing the integration purely from scratch
- For **Paradex**, prefer the official Python SDK instead of implementing the integration purely from scratch
- For **Hyperliquid**, prefer the official Python SDK instead of implementing the integration purely from scratch
- For **EdgeX**, prefer the official Python SDK instead of implementing the integration purely from scratch
- For **Nado**, prefer the official Python SDK instead of implementing the integration purely from scratch, and use API v2 where applicable
- For **Variational**, use the official API docs as the primary implementation reference unless an SDK is later selected
- The provided official docs for Extended, Paradex, Hyperliquid, EdgeX, and Nado should be used as implementation references in addition to SDK capabilities
- In implementation, some venues may start as structured adapter stubs until exact websocket/REST contracts are confirmed
- The framework should be built so incomplete exchange support does not block the rest of the platform
