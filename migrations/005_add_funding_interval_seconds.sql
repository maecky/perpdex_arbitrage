ALTER TABLE funding_snapshots
  ADD COLUMN IF NOT EXISTS funding_interval_seconds INTEGER;

UPDATE funding_snapshots
SET funding_interval_seconds = GREATEST(1, funding_interval_hours) * 3600
WHERE funding_interval_seconds IS NULL;

ALTER TABLE funding_snapshots
  ALTER COLUMN funding_interval_seconds SET DEFAULT 3600;

ALTER TABLE funding_snapshots
  ALTER COLUMN funding_interval_seconds SET NOT NULL;

UPDATE funding_snapshots
SET funding_interval_seconds = 86400
WHERE exchange_code = 'nado';

UPDATE funding_snapshots
SET funding_interval_seconds = GREATEST(3600, ((raw_payload->>'fundingRateIntervalMin')::INTEGER * 60))
WHERE exchange_code = 'edgex'
  AND raw_payload ? 'fundingRateIntervalMin'
  AND COALESCE((raw_payload->>'fundingRateIntervalMin')::INTEGER, 0) > 0;

UPDATE funding_snapshots
SET funding_interval_seconds = GREATEST(3600, ((raw_payload->>'funding_interval_s')::INTEGER))
WHERE exchange_code = 'variational'
  AND raw_payload ? 'funding_interval_s'
  AND COALESCE((raw_payload->>'funding_interval_s')::INTEGER, 0) > 0;
