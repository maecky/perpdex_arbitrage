import React from 'react'
import { useQueryClient } from '@tanstack/react-query'

import FundingTable from './components/FundingTable'
import { useExchanges } from './hooks/useExchanges'
import { useFundingRates } from './hooks/useFundingRates'
import { useInstruments } from './hooks/useInstruments'
import {
  formatRate,
  getMagnitudeClass,
  getTimeframeLabel,
  normalizeRows,
  TIMEFRAME_OPTIONS,
} from './lib/funding'

const HistoryDrawer = React.lazy(() => import('./components/HistoryDrawer'))

const STORAGE_KEY = 'perpdex-visible-exchanges'
const REFRESH_MS = 30_000
const DEFAULT_TIMEFRAME = '8h'

function getInitialSymbolFilter() {
  const params = new URLSearchParams(window.location.search)
  return params.get('symbol') ?? ''
}

function updateSymbolInUrl(symbol) {
  const url = new URL(window.location.href)

  if (symbol) {
    url.searchParams.set('symbol', symbol)
  } else {
    url.searchParams.delete('symbol')
  }

  window.history.replaceState({}, '', `${url.pathname}${url.search}`)
}

function formatUpdatedAt(data) {
  const latest = data
    .map((item) => item.ts)
    .filter(Boolean)
    .sort()
    .at(-1)

  if (!latest) {
    return 'Waiting for first funding snapshot'
  }

  return new Intl.DateTimeFormat(undefined, {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    month: 'short',
    day: 'numeric',
  }).format(new Date(latest))
}

export default function App() {
  const queryClient = useQueryClient()
  const [symbolFilter, setSymbolFilter] = React.useState(getInitialSymbolFilter)
  const [visibleExchangeCodes, setVisibleExchangeCodes] = React.useState(null)
  const [sorting, setSorting] = React.useState([])
  const [selection, setSelection] = React.useState(null)
  const [timeframe, setTimeframe] = React.useState(DEFAULT_TIMEFRAME)
  const [nextRefreshAt, setNextRefreshAt] = React.useState(Date.now() + REFRESH_MS)
  const [now, setNow] = React.useState(Date.now())

  const exchangesQuery = useExchanges()
  const instrumentsQuery = useInstruments()
  const fundingRatesQuery = useFundingRates()

  const exchanges = React.useMemo(
    () => (exchangesQuery.data ?? []).filter((exchange) => exchange.active),
    [exchangesQuery.data],
  )

  React.useEffect(() => {
    updateSymbolInUrl(symbolFilter)
  }, [symbolFilter])

  React.useEffect(() => {
    if (exchanges.length === 0) {
      return
    }

    const stored = window.localStorage.getItem(STORAGE_KEY)

    if (stored) {
      try {
        const parsed = JSON.parse(stored)
        const allowed = parsed.filter((code) => exchanges.some((exchange) => exchange.code === code))
        setVisibleExchangeCodes(allowed)
        return
      } catch {
        window.localStorage.removeItem(STORAGE_KEY)
      }
    }

    setVisibleExchangeCodes(exchanges.map((exchange) => exchange.code))
  }, [exchanges])

  React.useEffect(() => {
    if (visibleExchangeCodes !== null) {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(visibleExchangeCodes))
    }
  }, [visibleExchangeCodes])

  React.useEffect(() => {
    setNextRefreshAt(Date.now() + REFRESH_MS)
  }, [fundingRatesQuery.dataUpdatedAt])

  React.useEffect(() => {
    const timer = window.setInterval(() => {
      setNow(Date.now())

      if (Date.now() >= nextRefreshAt) {
        setNextRefreshAt(Date.now() + REFRESH_MS)
      }
    }, 1000)

    return () => window.clearInterval(timer)
  }, [nextRefreshAt])

  const { exchanges: visibleExchanges, rows } = React.useMemo(
    () =>
      normalizeRows(
        fundingRatesQuery.data ?? [],
        exchanges,
        instrumentsQuery.data ?? [],
        symbolFilter,
        visibleExchangeCodes ?? exchanges.map((exchange) => exchange.code),
      ),
    [exchanges, fundingRatesQuery.data, instrumentsQuery.data, symbolFilter, visibleExchangeCodes],
  )

  const refreshCountdown = Math.max(0, Math.ceil((nextRefreshAt - now) / 1000))

  const selectAllExchanges = () => {
    setVisibleExchangeCodes(exchanges.map((exchange) => exchange.code))
  }

  const deselectAllExchanges = () => {
    setVisibleExchangeCodes([])
  }

  const toggleExchange = (code) => {
    setVisibleExchangeCodes((current) =>
      (current ?? []).includes(code)
        ? current.filter((item) => item !== code)
        : [...(current ?? []), code],
    )
  }

  const handleRefresh = async () => {
    await queryClient.invalidateQueries({ queryKey: ['funding-latest'] })
  }

  const hasError = exchangesQuery.isError || instrumentsQuery.isError || fundingRatesQuery.isError
  const error = exchangesQuery.error ?? instrumentsQuery.error ?? fundingRatesQuery.error

  return (
    <div className="min-h-screen bg-grain px-4 py-6 font-body text-ink sm:px-6 lg:px-10">
      <div className="mx-auto max-w-7xl">
        <div className="relative overflow-hidden rounded-[36px] border border-white/60 bg-white/55 px-6 py-6 shadow-panel backdrop-blur xl:px-8">
          <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-sky-300 to-transparent" />

          <header className="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-3xl">
              <p className="text-xs font-semibold uppercase tracking-[0.28em] text-ocean/70">
                Multi-exchange funding monitor
              </p>
              <h1 className="mt-3 font-display text-4xl leading-none text-slate-950 sm:text-5xl">
                Watch funding rotate across the perp market.
              </h1>
              <p className="mt-4 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base">
                Live funding snapshots from the PerpDex API, mapped by symbol so you can spot venue divergence, stale markets, and directional carry faster.
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-3xl border border-white/70 bg-white/70 px-4 py-3">
                <div className="text-xs uppercase tracking-[0.24em] text-slate-400">Symbols</div>
                <div className="mt-2 text-2xl font-semibold text-slate-950">{rows.length}</div>
              </div>
              <div className="rounded-3xl border border-white/70 bg-white/70 px-4 py-3">
                <div className="text-xs uppercase tracking-[0.24em] text-slate-400">Venues</div>
                <div className="mt-2 text-2xl font-semibold text-slate-950">{visibleExchanges.length}</div>
              </div>
              <div className="rounded-3xl border border-white/70 bg-white/70 px-4 py-3">
                <div className="text-xs uppercase tracking-[0.24em] text-slate-400">Auto refresh</div>
                <div className="mt-2 text-2xl font-semibold text-slate-950">{refreshCountdown}s</div>
              </div>
            </div>
          </header>

          <section className="mt-8 grid gap-4 xl:grid-cols-[1.5fr,1fr]">
            <div className="rounded-[28px] border border-white/60 bg-white/80 p-5 shadow-panel">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-400">
                    Search symbol
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {TIMEFRAME_OPTIONS.map((option) => {
                      const selected = option === timeframe

                      return (
                        <button
                          key={option}
                          type="button"
                          onClick={() => setTimeframe(option)}
                          className={`rounded-full px-3 py-2 text-xs font-semibold uppercase tracking-[0.16em] transition ${
                            selected
                              ? 'bg-slate-950 text-white'
                              : 'border border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:text-slate-950'
                          }`}
                        >
                          {option}
                        </button>
                      )
                    })}
                  </div>
                  <div className="mt-2 flex flex-wrap gap-3">
                    <input
                      value={symbolFilter}
                      onChange={(event) => setSymbolFilter(event.target.value)}
                      placeholder="BTC, ETH, SOL..."
                      className="min-w-64 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm outline-none ring-0 transition placeholder:text-slate-400 focus:border-sky-400"
                    />
                    <button
                      type="button"
                      onClick={() => setSymbolFilter('')}
                      className="rounded-2xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-600 transition hover:border-slate-300 hover:text-slate-950"
                    >
                      Clear filter
                    </button>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                  <div className="rounded-2xl bg-sky-50 px-4 py-3 text-sm text-sky-900">
                    View <span className="font-semibold">{getTimeframeLabel(timeframe)}</span>
                  </div>
                  <div className="rounded-2xl bg-slate-100 px-4 py-3 text-sm text-slate-600">
                    Last updated <span className="font-semibold text-slate-950">{formatUpdatedAt(fundingRatesQuery.data ?? [])}</span>
                  </div>
                  <button
                    type="button"
                    onClick={handleRefresh}
                    className="rounded-2xl bg-slate-950 px-4 py-3 text-sm font-semibold text-white transition hover:bg-slate-800"
                  >
                    Refresh now
                  </button>
                </div>
              </div>
            </div>

            <div className="rounded-[28px] border border-white/60 bg-white/80 p-5 shadow-panel">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-400">
                    Visible exchanges
                  </p>
                  <p className="mt-2 text-sm text-slate-600">Choose which venue columns stay in the board.</p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={selectAllExchanges}
                    className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold uppercase tracking-[0.16em] text-slate-600 transition hover:border-slate-300 hover:text-slate-950"
                  >
                    All
                  </button>
                  <button
                    type="button"
                    onClick={deselectAllExchanges}
                    className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold uppercase tracking-[0.16em] text-slate-600 transition hover:border-slate-300 hover:text-slate-950"
                  >
                    None
                  </button>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                {exchanges.map((exchange) => {
                  const selected = (visibleExchangeCodes ?? []).includes(exchange.code)

                  return (
                    <label
                      key={exchange.code}
                      className={`flex cursor-pointer items-center gap-2 rounded-full border px-3 py-2 text-sm transition ${
                        selected
                          ? 'border-sky-300 bg-sky-50 text-sky-900'
                          : 'border-slate-200 bg-white text-slate-500'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={selected}
                        onChange={() => toggleExchange(exchange.code)}
                        className="size-4 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
                      />
                      <span className="font-medium uppercase tracking-[0.12em]">{exchange.code}</span>
                    </label>
                  )
                })}
              </div>
            </div>
          </section>

          <section className="mt-8">
            {hasError ? (
              <div className="rounded-[28px] border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700">
                {error.message}
              </div>
            ) : exchangesQuery.isLoading || instrumentsQuery.isLoading || fundingRatesQuery.isLoading ? (
              <div className="rounded-[28px] border border-white/60 bg-white/80 px-5 py-12 text-center text-sm text-slate-500 shadow-panel">
                Loading funding board...
              </div>
            ) : (
              <>
                <div className="hidden md:block">
                  <FundingTable
                    data={rows}
                    exchanges={visibleExchanges}
                    onSelectSymbol={(row, exchange) =>
                      setSelection({ row, exchange: exchange ?? null })
                    }
                    sorting={sorting}
                    setSorting={setSorting}
                    timeframe={timeframe}
                  />
                </div>

                <div className="grid gap-4 md:hidden">
                  {rows.length === 0 ? (
                    <div className="rounded-[28px] border border-white/60 bg-white/80 px-5 py-12 text-center text-sm text-slate-500 shadow-panel">
                      No symbols match the current filter.
                    </div>
                  ) : (
                    rows.map((row) => (
                      <article
                        key={row.symbol}
                        className="overflow-hidden rounded-[28px] border border-white/60 bg-white/80 shadow-panel"
                      >
                        <button
                          type="button"
                          onClick={() => setSelection({ row, exchange: null })}
                          className="flex w-full items-center justify-between gap-3 px-5 py-4 text-left"
                        >
                          <div>
                            <div className="text-xs font-semibold uppercase tracking-[0.22em] text-slate-400">
                              Symbol
                            </div>
                            <div className="mt-1 font-display text-2xl text-slate-950">{row.symbol}</div>
                          </div>
                          <div className="rounded-full bg-sky-50 px-3 py-2 text-xs font-semibold uppercase tracking-[0.16em] text-sky-800">
                            Open chart
                          </div>
                        </button>

                        <div className="grid gap-3 border-t border-slate-100 px-5 py-4">
                          {visibleExchanges.length === 0 ? (
                            <div className="rounded-2xl bg-slate-100 px-4 py-3 text-sm text-slate-500">
                              Select at least one exchange to view funding cells.
                            </div>
                          ) : (
                            visibleExchanges.map((exchange) => {
                              const snapshot = row.rates[exchange.code]
                              const value = snapshot?.funding_rate ?? null

                              return (
                                <button
                                  key={exchange.code}
                                  type="button"
                                  onClick={() => setSelection({ row, exchange: exchange.code })}
                                  className="flex items-center justify-between gap-4 rounded-2xl border border-slate-100 bg-white px-4 py-3 text-left"
                                >
                                  <div>
                                    <div className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-400">
                                      {exchange.code}
                                    </div>
                                    <div className="mt-1 text-sm text-slate-600">{exchange.name}</div>
                                  </div>
                                  <span
                                    className={`rounded-full px-3 py-2 text-sm font-semibold tabular-nums ${getMagnitudeClass(snapshot ?? value, timeframe)}`}
                                  >
                                    {formatRate(snapshot ?? value, timeframe)}
                                  </span>
                                </button>
                              )
                            })
                          )}
                        </div>
                        {visibleExchanges.length > 0 ? (
                          <div className="border-t border-slate-100 px-5 py-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-400">
                            {visibleExchanges
                              .map((exchange) => {
                                const sourceInterval = row.rates[exchange.code]?.funding_interval_hours
                                return `${exchange.code} src ${sourceInterval ? `${sourceInterval}h` : '--'}`
                              })
                              .join(' • ')}
                          </div>
                        ) : null}
                      </article>
                    ))
                  )}
                </div>
              </>
            )}
          </section>
        </div>
      </div>

      <React.Suspense fallback={null}>
        <HistoryDrawer
          selection={selection}
          onClose={() => setSelection(null)}
          exchanges={exchanges}
          timeframe={timeframe}
        />
      </React.Suspense>
    </div>
  )
}
