UPDATE funding_snapshots
SET
  funding_interval_hours = 24,
  funding_rate = funding_rate_raw / 24
WHERE exchange_code = 'nado';
