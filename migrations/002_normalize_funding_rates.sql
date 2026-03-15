ALTER TABLE funding_snapshots
  ADD COLUMN IF NOT EXISTS funding_rate_raw NUMERIC(28, 18);

ALTER TABLE funding_snapshots
  ADD COLUMN IF NOT EXISTS funding_interval_hours INTEGER;

UPDATE funding_snapshots
SET funding_rate_raw = funding_rate
WHERE funding_rate_raw IS NULL;

UPDATE funding_snapshots
SET funding_interval_hours = 1
WHERE funding_interval_hours IS NULL;

ALTER TABLE funding_snapshots
  ALTER COLUMN funding_rate_raw SET NOT NULL;

ALTER TABLE funding_snapshots
  ALTER COLUMN funding_interval_hours SET DEFAULT 1;

ALTER TABLE funding_snapshots
  ALTER COLUMN funding_interval_hours SET NOT NULL;
