export function formatRate(value) {
  if (value === null || value === undefined) {
    return '--'
  }

  return `${(Number(value) * 100).toFixed(4)}%`
}

export function getMagnitudeClass(value) {
  if (value === null || value === undefined) {
    return 'bg-slate-100 text-slate-400'
  }

  const magnitude = Math.min(Math.abs(Number(value)) * 12000, 1)

  if (value > 0) {
    if (magnitude > 0.66) return 'bg-emerald-700 text-emerald-50'
    if (magnitude > 0.33) return 'bg-emerald-200 text-emerald-900'
    return 'bg-emerald-100 text-emerald-800'
  }

  if (value < 0) {
    if (magnitude > 0.66) return 'bg-rose-700 text-rose-50'
    if (magnitude > 0.33) return 'bg-rose-200 text-rose-900'
    return 'bg-rose-100 text-rose-800'
  }

  return 'bg-slate-100 text-slate-600'
}

export function getSpread(row, exchanges) {
  const values = exchanges
    .map((exchange) => row.rates[exchange.code]?.funding_rate)
    .filter((value) => value !== null && value !== undefined)
    .map(Number)

  if (values.length < 2) {
    return null
  }

  return Math.max(...values) - Math.min(...values)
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
