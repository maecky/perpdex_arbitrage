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

function formatTimestamp(value) {
  return new Intl.DateTimeFormat(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

function toChartData(history, timeframe) {
  const points = new Map()

  history
    .slice()
    .reverse()
    .forEach((entry) => {
      const key = entry.ts
      const point = points.get(key) ?? { ts: key, label: formatTimestamp(key) }
      const converted = convertFundingRate(entry, timeframe)
      point[entry.exchange_code] = converted === null ? null : converted * 100
      points.set(key, point)
    })

  return Array.from(points.values())
}

export default function HistoryDrawer({ selection, onClose, exchanges, timeframe }) {
  const { row, exchange } = selection ?? {}
  const { data, isLoading, isError, error } = useFundingHistory(selection)

  const chartData = React.useMemo(() => toChartData(data ?? [], timeframe), [data, timeframe])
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
                  <XAxis dataKey="label" minTickGap={32} tick={{ fontSize: 12 }} />
                  <YAxis tickFormatter={(value) => `${value.toFixed(3)}%`} tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(value) => `${Number(value).toFixed(4)}%`} />
                  <Legend />
                  {series.map((code, index) => (
                    <Line
                      key={code}
                      type="monotone"
                      dataKey={code}
                      stroke={SERIES_COLORS[index % SERIES_COLORS.length]}
                      strokeWidth={2}
                      dot={false}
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
