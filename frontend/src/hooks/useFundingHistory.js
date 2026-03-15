import React from 'react'
import { useQueries } from '@tanstack/react-query'

import { getFundingHistory } from '../api'

export function useFundingHistory(selection) {
  const requests = React.useMemo(() => {
    if (!selection?.row) {
      return []
    }

    return Object.entries(selection.row.rates)
      .filter(([, snapshot]) => snapshot)
      .filter(([exchangeCode]) => !selection.exchange || selection.exchange === exchangeCode)
      .map(([exchangeCode, snapshot]) => ({
        exchange: exchangeCode,
        symbol: snapshot.symbol,
      }))
  }, [selection])

  const queries = useQueries({
    queries: requests.map(({ exchange, symbol }) => ({
      queryKey: ['funding-history', exchange, symbol],
      queryFn: () => getFundingHistory({ symbol, exchange, limit: 2000 }),
      enabled: Boolean(symbol),
    })),
  })

  return {
    data: queries.flatMap((query) => query.data ?? []),
    isLoading: queries.some((query) => query.isLoading),
    isError: queries.some((query) => query.isError),
    error: queries.find((query) => query.error)?.error ?? null,
  }
}
