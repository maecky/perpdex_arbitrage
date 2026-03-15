UPDATE funding_snapshots
SET
  funding_interval_hours = GREATEST(1, ((raw_payload->>'fundingRateIntervalMin')::INTEGER / 60)),
  funding_rate = funding_rate_raw / GREATEST(1, ((raw_payload->>'fundingRateIntervalMin')::INTEGER / 60))
WHERE exchange_code = 'edgex'
  AND raw_payload ? 'fundingRateIntervalMin'
  AND COALESCE((raw_payload->>'fundingRateIntervalMin')::INTEGER, 0) > 0;

UPDATE funding_snapshots
SET
  funding_interval_hours = GREATEST(1, (raw_payload->>'funding_period_hours')::INTEGER),
  funding_rate = funding_rate_raw / GREATEST(1, (raw_payload->>'funding_period_hours')::INTEGER)
WHERE exchange_code = 'paradex'
  AND raw_payload ? 'funding_period_hours'
  AND COALESCE((raw_payload->>'funding_period_hours')::INTEGER, 0) > 0;

UPDATE funding_snapshots
SET
  funding_interval_hours = GREATEST(1, ((raw_payload->>'funding_interval_s')::INTEGER / 3600)),
  funding_rate = funding_rate_raw / GREATEST(1, ((raw_payload->>'funding_interval_s')::INTEGER / 3600))
WHERE exchange_code = 'variational'
  AND raw_payload ? 'funding_interval_s'
  AND COALESCE((raw_payload->>'funding_interval_s')::INTEGER, 0) > 0;
