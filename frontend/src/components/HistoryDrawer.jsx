import React from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { useFundingHistory } from '../hooks/useFundingHistory'
import { convertFundingRate, getTimeframeLabel } from '../lib/funding'

const SERIES_COLORS = ['#0f766e', '#0284c7', '#8b5cf6', '#dc2626', '#ea580c', '#65a30d']
const CHART_TIMEFRAME_OPTIONS = ['1m', '15m', '1h', '4h', '8h', '1d', '1w']
const CHART_BUCKET_COUNTS = {
  '1m': 90,
  '15m': 96,
  '1h': 120,
  '4h': 120,
  '8h': 90,
  '1d': 90,
  '1w': 52,
}

function formatTimestamp(value, chartTimeframe = '1h') {
  const options =
    chartTimeframe === '1m' || chartTimeframe === '15m'
      ? { hour: '2-digit', minute: '2-digit', second: '2-digit' }
      : chartTimeframe === '1h' || chartTimeframe === '4h' || chartTimeframe === '8h'
        ? { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }
        : { month: 'short', day: 'numeric' }

  return new Intl.DateTimeFormat(undefined, {
    ...options,
  }).format(new Date(value))
}

function getChartTimestamp(entry) {
  const rawValue = entry.funding_time ?? entry.ts
  const timestamp = new Date(rawValue).getTime()

  if (Number.isNaN(timestamp)) {
    return null
  }

  return timestamp
}

function getRangeMs(timeframe) {
  const seconds = {
    '1m': 60,
    '15m': 900,
    '1h': 3600,
    '4h': 14400,
    '8h': 28800,
    '1d': 86400,
    '1w': 604800,
  }[timeframe]

  return (seconds ?? 3600) * 1000
}

function getBucketCount(timeframe) {
  return CHART_BUCKET_COUNTS[timeframe] ?? 120
}

function toChartData(history, timeframe, chartTimeframe) {
  if (history.length === 0) {
    return []
  }

  const rangeMs = getRangeMs(chartTimeframe)
  const bucketSizeMs = getRangeMs(chartTimeframe)
  const bucketCount = getBucketCount(chartTimeframe)
  const latestTimestamp = Math.max(
    ...history.map((entry) => getChartTimestamp(entry)).filter((value) => value !== null),
  )

  if (!Number.isFinite(latestTimestamp)) {
    return []
  }

  const alignedEnd = Math.ceil(latestTimestamp / bucketSizeMs) * bucketSizeMs
  const start = alignedEnd - bucketSizeMs * (bucketCount - 1)
  const seriesByExchange = new Map()

  history.forEach((entry) => {
    const timestamp = getChartTimestamp(entry)
    if (timestamp === null || timestamp < start || timestamp > alignedEnd) {
      return
    }

    const existing = seriesByExchange.get(entry.exchange_code) ?? []
    existing.push({ timestamp, entry })
    seriesByExchange.set(entry.exchange_code, existing)
  })

  seriesByExchange.forEach((entries) => {
    entries.sort((left, right) => left.timestamp - right.timestamp)
  })

  const points = []

  for (let index = 0; index < bucketCount; index += 1) {
    const bucketEnd = start + bucketSizeMs * index
    const point = { ts: bucketEnd }

    seriesByExchange.forEach((entries, exchangeCode) => {
      let latestEntry = null

      for (const item of entries) {
        if (item.timestamp <= bucketEnd) {
          latestEntry = item.entry
        } else {
          break
        }
      }

      if (latestEntry) {
        const converted = convertFundingRate(latestEntry, timeframe)
        point[exchangeCode] = converted === null ? null : converted * 100
      } else {
        point[exchangeCode] = null
      }
    })

    points.push(point)
  }

  return points
}

export default function HistoryDrawer({ selection, onClose, exchanges, timeframe }) {
  const { row, exchange } = selection ?? {}
  const { data, isLoading, isError, error } = useFundingHistory(selection)
  const [chartTimeframe, setChartTimeframe] = React.useState('1h')

  React.useEffect(() => {
    setChartTimeframe('1h')
  }, [selection])

  const chartData = React.useMemo(
    () => toChartData(data ?? [], timeframe, chartTimeframe),
    [chartTimeframe, data, timeframe],
  )
  const series = React.useMemo(() => {
    const codes = exchange
      ? [exchange]
      : Array.from(new Set((data ?? []).map((entry) => entry.exchange_code)))

    return codes
  }, [data, exchange])

  if (!selection) {
    return null
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/30 backdrop-blur-sm">
      <div className="h-full w-full max-w-2xl overflow-auto border-l border-white/40 bg-white/95 p-6 shadow-2xl">
        <div className="mb-6 flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">
              Funding history
            </p>
            <h2 className="mt-2 font-display text-3xl text-slate-950">
              {row?.symbol} {exchange ? `on ${exchange.toUpperCase()}` : 'across venues'}
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Compare the latest 500 snapshots from {exchange ? 'the selected venue' : 'each venue'}.
            </p>
            <p className="mt-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-400">
              Viewing {getTimeframeLabel(timeframe)} funding
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {Object.entries(row?.rates ?? {}).map(([code, snapshot]) => (
                <span
                  key={code}
                  className="rounded-full bg-slate-100 px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-600"
                >
                  {code} src {snapshot?.funding_interval_hours ?? '--'}h
                </span>
              ))}
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {CHART_TIMEFRAME_OPTIONS.map((option) => {
                const selected = option === chartTimeframe

                return (
                  <button
                    key={option}
                    type="button"
                    onClick={() => setChartTimeframe(option)}
                    className={`rounded-full px-3 py-2 text-[10px] font-semibold uppercase tracking-[0.16em] transition ${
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
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-600 transition hover:border-slate-300 hover:text-slate-950"
          >
            Close
          </button>
        </div>

        <div className="rounded-[28px] border border-slate-200 bg-slate-50 p-4">
          {isLoading ? (
            <div className="flex h-80 items-center justify-center text-sm text-slate-500">
              Loading chart...
            </div>
          ) : isError ? (
            <div className="flex h-80 items-center justify-center text-sm text-rose-600">
              {error.message}
            </div>
          ) : chartData.length === 0 ? (
            <div className="flex h-80 items-center justify-center text-sm text-slate-500">
              No history available for this symbol yet.
            </div>
          ) : (
            <div className="h-80 w-full">
              <ResponsiveContainer>
                <LineChart data={chartData} margin={{ top: 20, right: 12, bottom: 8, left: 0 }}>
                  <CartesianGrid stroke="#d7e3f3" strokeDasharray="4 4" />
                  <XAxis
                    type="number"
                    dataKey="ts"
                    scale="time"
                    domain={['dataMin', 'dataMax']}
                    tickFormatter={(value) => formatTimestamp(value, chartTimeframe)}
                    minTickGap={32}
                    tick={{ fontSize: 12 }}
                  />
                  <YAxis tickFormatter={(value) => `${value.toFixed(3)}%`} tick={{ fontSize: 12 }} />
                  <Tooltip
                    labelFormatter={(value) => formatTimestamp(value, chartTimeframe)}
                    formatter={(value) => `${Number(value).toFixed(4)}%`}
                  />
                  <Legend />
                  {series.map((code, index) => (
                    <Line
                      key={code}
                      type="monotone"
                      dataKey={code}
                      stroke={SERIES_COLORS[index % SERIES_COLORS.length]}
                      strokeWidth={2}
                      dot={false}
                      activeDot={{ r: 5 }}
                      connectNulls
                      name={
                        exchanges.find((item) => item.code === code)?.name ?? code.toUpperCase()
                      }
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
