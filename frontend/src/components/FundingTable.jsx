import React from 'react'
import clsx from 'clsx'
import {
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
} from '@tanstack/react-table'
import {
  convertFundingRate,
  formatRate,
  getMagnitudeClass,
  getSpread,
  getTimeframeLabel,
} from '../lib/funding'

export default function FundingTable({
  data,
  exchanges,
  onSelectSymbol,
  sorting,
  setSorting,
  timeframe,
}) {
  const columns = React.useMemo(() => {
    const symbolColumn = {
      accessorKey: 'symbol',
      header: 'Symbol',
      cell: ({ row }) => {
        const spread = getSpread(row.original, exchanges, timeframe)

        return (
          <button
            type="button"
            onClick={() => onSelectSymbol(row.original)}
            className="flex w-full flex-col items-start gap-1 rounded-2xl px-3 py-2 text-left transition hover:bg-sky-50"
          >
            <span className="font-semibold tracking-[0.2em] text-slate-900">
              {row.original.symbol}
            </span>
            <span className="text-xs text-slate-500">
              {spread === null ? 'Single venue' : `${getTimeframeLabel(timeframe)} spread ${(spread * 100).toFixed(4)}%`}
            </span>
          </button>
        )
      },
      sortingFn: 'alphanumeric',
    }

    const exchangeColumns = exchanges.map((exchange) => ({
      id: exchange.code,
      accessorFn: (row) => convertFundingRate(row.rates[exchange.code] ?? null, timeframe),
      header: () => (
        <div className="space-y-1">
          <div>{exchange.code.toUpperCase()}</div>
          <div className="text-[10px] font-medium uppercase tracking-[0.18em] text-slate-400">
            {exchange.name}
          </div>
        </div>
      ),
      cell: ({ row }) => {
        const snapshot = row.original.rates[exchange.code]
        const value = snapshot?.funding_rate ?? null
        const sourceInterval = snapshot?.funding_interval_hours ?? null

        return (
          <button
            type="button"
            onClick={() => onSelectSymbol(row.original, exchange.code)}
            className={clsx(
              'flex w-full flex-col items-center gap-1 rounded-2xl px-3 py-3 text-center text-sm font-semibold tabular-nums transition hover:scale-[1.01]',
              getMagnitudeClass(snapshot ?? value, timeframe),
            )}
          >
            <span>{formatRate(snapshot ?? value, timeframe)}</span>
            <span className="text-[10px] font-medium uppercase tracking-[0.16em] opacity-70">
              {sourceInterval ? `src ${sourceInterval}h` : 'src --'}
            </span>
          </button>
        )
      },
    }))

    return [symbolColumn, ...exchangeColumns]
  }, [exchanges, onSelectSymbol, timeframe])

  const table = useReactTable({
    data,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  })

  return (
    <div className="overflow-hidden rounded-[28px] border border-white/60 bg-white/80 shadow-panel backdrop-blur">
      <div className="max-h-[65vh] overflow-auto">
        <table className="min-w-full border-separate border-spacing-0">
          <thead className="sticky top-0 z-10 bg-slate-950 text-left text-xs uppercase tracking-[0.2em] text-white">
            {table.getHeaderGroups().map((headerGroup) => (
              <tr key={headerGroup.id}>
                {headerGroup.headers.map((header) => (
                  <th key={header.id} className="px-4 py-4 font-medium first:min-w-48">
                    {header.isPlaceholder ? null : (
                      <button
                        type="button"
                        onClick={header.column.getToggleSortingHandler()}
                        className="flex items-center gap-2 text-left"
                      >
                        {flexRender(header.column.columnDef.header, header.getContext())}
                        <span className="text-[10px] text-slate-400">
                          {{ asc: 'UP', desc: 'DN' }[header.column.getIsSorted()] ?? ''}
                        </span>
                      </button>
                    )}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.length === 0 ? (
              <tr>
                <td
                  colSpan={Math.max(1, exchanges.length + 1)}
                  className="px-6 py-12 text-center text-sm text-slate-500"
                >
                  No symbols match the current filter.
                </td>
              </tr>
            ) : (
              table.getRowModel().rows.map((row) => (
                <tr key={row.id} className="border-b border-slate-100 align-top last:border-b-0">
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id} className="px-3 py-3">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
