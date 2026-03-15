import { describe, expect, it } from 'vitest'

import { convertFundingRate, formatRate, getMagnitudeClass, normalizeRows } from '../funding'

describe('normalizeRows', () => {
  const exchanges = [
    { code: 'hyperliquid', name: 'Hyperliquid' },
    { code: 'paradex', name: 'Paradex' },
  ]

  const instruments = [
    {
      exchange_code: 'hyperliquid',
      external_symbol: 'BTC',
      normalized_symbol: 'BTC',
    },
    {
      exchange_code: 'paradex',
      external_symbol: 'BTC-USD-PERP',
      normalized_symbol: 'BTC',
    },
    {
      exchange_code: 'hyperliquid',
      external_symbol: 'ETH',
      normalized_symbol: 'ETH',
    },
  ]

  const fundingRates = [
    { exchange_code: 'hyperliquid', symbol: 'BTC', funding_rate: 0.0001 },
    { exchange_code: 'paradex', symbol: 'BTC-USD-PERP', funding_rate: -0.0002 },
    { exchange_code: 'hyperliquid', symbol: 'ETH', funding_rate: 0.0003 },
  ]

  it('keeps a union of symbols and only selected exchanges', () => {
    const result = normalizeRows(fundingRates, exchanges, instruments, '', ['hyperliquid'])

    expect(result.exchanges.map((exchange) => exchange.code)).toEqual(['hyperliquid'])
    expect(result.rows).toHaveLength(2)
    expect(result.rows.find((row) => row.symbol === 'BTC')?.rates.hyperliquid).toMatchObject({
      symbol: 'BTC',
      normalized_symbol: 'BTC',
    })
  })

  it('merges exchange symbols onto one normalized row', () => {
    const result = normalizeRows(fundingRates, exchanges, instruments, '', [
      'hyperliquid',
      'paradex',
    ])

    expect(result.rows.find((row) => row.symbol === 'BTC')?.rates).toMatchObject({
      hyperliquid: { symbol: 'BTC' },
      paradex: { symbol: 'BTC-USD-PERP' },
    })
  })

  it('filters symbols case-insensitively', () => {
    const result = normalizeRows(fundingRates, exchanges, instruments, 'eth', [
      'hyperliquid',
      'paradex',
    ])

    expect(result.rows.map((row) => row.symbol)).toEqual(['ETH'])
  })
})

describe('getMagnitudeClass', () => {
  it('returns green classes for positive values', () => {
    expect(getMagnitudeClass(0.0001)).toContain('bg-emerald-')
  })

  it('returns red classes for negative values', () => {
    expect(getMagnitudeClass(-0.0001)).toContain('bg-rose-')
  })

  it('returns neutral classes for null values', () => {
    expect(getMagnitudeClass(null)).toBe('bg-slate-100 text-slate-400')
  })
})

describe('timeframe conversions', () => {
  it('scales hourly funding to larger windows', () => {
    expect(convertFundingRate(0.001, '4h')).toBeCloseTo(0.004)
    expect(convertFundingRate(0.001, '1d')).toBeCloseTo(0.024)
  })

  it('annualizes hourly funding for apy view', () => {
    expect(convertFundingRate(0.001, 'APY')).toBeGreaterThan(0.001)
    expect(formatRate(0.001, '8h')).toBe('0.8000%')
  })

  it('annualizes from source cadence when raw interval data exists', () => {
    const snapshot = {
      funding_rate: 0.0001,
      funding_rate_raw: 0.0008,
      funding_interval_hours: 8,
    }

    expect(convertFundingRate(snapshot, 'APY')).toBeCloseTo(0.0008 * 1095)
  })

  it('formats very large apy values without compounding explosions', () => {
    const snapshot = {
      funding_rate: 0.0090895,
      funding_rate_raw: 0.072716,
      funding_interval_hours: 8,
    }

    expect(formatRate(snapshot, 'APY')).toBe('7962.4020%')
  })

  it('treats variational raw funding as already annualized', () => {
    const snapshot = {
      exchange_code: 'variational',
      funding_rate: 0.080343 / 8760,
      funding_rate_raw: 0.080343,
      funding_interval_seconds: 28800,
      funding_interval_hours: 8,
    }

    expect(formatRate(snapshot, 'APY')).toBe('8.0343%')
    expect(formatRate(snapshot, '8h')).toBe('0.0073%')
  })
})
