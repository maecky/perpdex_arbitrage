export const TIMEFRAME_OPTIONS = ['1h', '4h', '8h', '1d', 'APY']

function toFundingSnapshot(valueOrSnapshot, fundingIntervalHours = 1, rawValue = null) {
  if (valueOrSnapshot === null || valueOrSnapshot === undefined) {
    return null
  }

  if (typeof valueOrSnapshot === 'object') {
    return {
      fundingRate: Number(valueOrSnapshot.funding_rate),
      fundingRateRaw:
        valueOrSnapshot.funding_rate_raw === null || valueOrSnapshot.funding_rate_raw === undefined
          ? null
          : Number(valueOrSnapshot.funding_rate_raw),
      exchangeCode: valueOrSnapshot.exchange_code ?? valueOrSnapshot.exchangeCode ?? null,
      fundingIntervalSeconds:
        valueOrSnapshot.funding_interval_seconds === null ||
        valueOrSnapshot.funding_interval_seconds === undefined
          ? null
          : Number(valueOrSnapshot.funding_interval_seconds),
      fundingIntervalHours: Number(valueOrSnapshot.funding_interval_hours) || 1,
    }
  }

  return {
    fundingRate: Number(valueOrSnapshot),
    fundingRateRaw: rawValue === null || rawValue === undefined ? null : Number(rawValue),
    exchangeCode: null,
    fundingIntervalSeconds: null,
    fundingIntervalHours: Number(fundingIntervalHours) || 1,
  }
}

export function convertFundingRate(
  valueOrSnapshot,
  timeframe = '1h',
  fundingIntervalHours = 1,
  rawValue = null,
) {
  const snapshot = toFundingSnapshot(valueOrSnapshot, fundingIntervalHours, rawValue)

  if (!snapshot) {
    return null
  }

  const hourlyRate = snapshot.fundingRate
  const intervalSeconds =
    snapshot.fundingIntervalSeconds && snapshot.fundingIntervalSeconds > 0
      ? snapshot.fundingIntervalSeconds
      : snapshot.fundingIntervalHours * 3600
  const isAnnualizedRaw = snapshot.exchangeCode === 'variational'
  const targetSeconds = { '1h': 3600, '4h': 14400, '8h': 28800, '1d': 86400 }[timeframe] ?? 3600

  if (timeframe === 'APY') {
    if (isAnnualizedRaw) {
      return snapshot.fundingRateRaw ?? hourlyRate * 24 * 365
    }

    const intervalRate =
      snapshot.fundingRateRaw === null ? hourlyRate * (intervalSeconds / 3600) : snapshot.fundingRateRaw
    return intervalRate * (31536000 / intervalSeconds)
  }

  if (isAnnualizedRaw) {
    const annualizedRate = snapshot.fundingRateRaw ?? hourlyRate * 24 * 365
    return annualizedRate * (targetSeconds / 31536000)
  }

  return hourlyRate * (targetSeconds / 3600)
}

export function formatRate(value, timeframe = '1h') {
  const converted = convertFundingRate(value, timeframe)

  if (converted === null || Number.isNaN(converted)) {
    return '--'
  }

  const percentage = converted * 100
  return `${Math.abs(percentage) >= 1_000_000 ? percentage.toExponential(2) : percentage.toFixed(4)}%`
}

export function getMagnitudeClass(value, timeframe = '1h') {
  const converted = convertFundingRate(value, timeframe)

  if (converted === null || converted === undefined) {
    return 'bg-slate-100 text-slate-400'
  }

  const scaledMagnitude = timeframe === 'APY' ? Math.abs(converted) : Math.abs(converted) * 12000
  const magnitude = Math.min(scaledMagnitude, 1)

  if (converted > 0) {
    if (magnitude > 0.66) return 'bg-emerald-700 text-emerald-50'
    if (magnitude > 0.33) return 'bg-emerald-200 text-emerald-900'
    return 'bg-emerald-100 text-emerald-800'
  }

  if (converted < 0) {
    if (magnitude > 0.66) return 'bg-rose-700 text-rose-50'
    if (magnitude > 0.33) return 'bg-rose-200 text-rose-900'
    return 'bg-rose-100 text-rose-800'
  }

  return 'bg-slate-100 text-slate-600'
}

export function getSpread(row, exchanges, timeframe = '1h') {
  const values = exchanges
    .map((exchange) => convertFundingRate(row.rates[exchange.code] ?? null, timeframe))
    .filter((value) => value !== null && value !== undefined)

  if (values.length < 2) {
    return null
  }

  return Math.max(...values) - Math.min(...values)
}

export function getTimeframeLabel(timeframe) {
  return timeframe === 'APY' ? 'Annualized' : timeframe
}

export function normalizeRows(
  fundingRates,
  exchanges,
  instruments,
  symbolFilter,
  visibleExchangeCodes,
) {
  const filteredCodes = new Set(visibleExchangeCodes)
  const exchangeList = exchanges.filter((exchange) => filteredCodes.has(exchange.code))
  const instrumentMap = new Map(
    instruments.map((instrument) => [
      `${instrument.exchange_code}:${instrument.external_symbol}`,
      instrument.normalized_symbol,
    ]),
  )
  const rows = new Map()

  fundingRates.forEach((item) => {
    const symbol = instrumentMap.get(`${item.exchange_code}:${item.symbol}`) ?? item.symbol
    const existing = rows.get(symbol) ?? { symbol, rates: {} }

    if (filteredCodes.has(item.exchange_code)) {
      existing.rates[item.exchange_code] = {
        ...item,
        normalized_symbol: symbol,
      }
    }

    rows.set(symbol, existing)
  })

  return {
    exchanges: exchangeList,
    rows: Array.from(rows.values()).filter((row) =>
      row.symbol.toLowerCase().includes(symbolFilter.toLowerCase()),
    ),
  }
}
