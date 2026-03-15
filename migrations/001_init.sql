CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS exchanges (
  code TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  venue_type TEXT NOT NULL DEFAULT 'dex',
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS instruments (
  id BIGSERIAL PRIMARY KEY,
  exchange_code TEXT NOT NULL REFERENCES exchanges(code) ON DELETE CASCADE,
  external_symbol TEXT NOT NULL,
  normalized_symbol TEXT NOT NULL,
  base_asset TEXT,
  quote_asset TEXT,
  category TEXT,
  is_tradfi BOOLEAN NOT NULL DEFAULT FALSE,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(exchange_code, external_symbol)
);

CREATE TABLE IF NOT EXISTS funding_snapshots (
  id BIGSERIAL,
  ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  exchange_code TEXT NOT NULL REFERENCES exchanges(code) ON DELETE CASCADE,
  symbol TEXT NOT NULL,
  funding_rate NUMERIC(28, 18) NOT NULL,
  funding_rate_raw NUMERIC(28, 18) NOT NULL,
  funding_interval_hours INTEGER NOT NULL DEFAULT 1,
  funding_interval_seconds INTEGER NOT NULL DEFAULT 3600,
  funding_time TIMESTAMPTZ,
  mark_price NUMERIC(28, 10),
  index_price NUMERIC(28, 10),
  open_interest NUMERIC(38, 10),
  raw_payload JSONB,
  PRIMARY KEY (id, ts)
);

SELECT create_hypertable('funding_snapshots', by_range('ts'), if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_funding_exchange_symbol_ts
  ON funding_snapshots (exchange_code, symbol, ts DESC);

CREATE TABLE IF NOT EXISTS ingestion_health (
  id BIGSERIAL,
  ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  exchange_code TEXT NOT NULL REFERENCES exchanges(code) ON DELETE CASCADE,
  channel TEXT NOT NULL,
  status TEXT NOT NULL,
  latency_ms INTEGER,
  message TEXT,
  raw_payload JSONB,
  PRIMARY KEY (id, ts)
);

SELECT create_hypertable('ingestion_health', by_range('ts'), if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_health_exchange_channel_ts
  ON ingestion_health (exchange_code, channel, ts DESC);
