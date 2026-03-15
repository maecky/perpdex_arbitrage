UPDATE funding_snapshots
SET funding_rate = funding_rate_raw / 8760
WHERE exchange_code = 'variational';
