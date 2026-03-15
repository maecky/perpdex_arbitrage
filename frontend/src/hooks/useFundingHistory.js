import { useQuery } from '@tanstack/react-query'

import { getFundingHistory } from '../api'

export function useFundingHistory({ symbol, exchange }) {
  return useQuery({
    queryKey: ['funding-history', symbol, exchange ?? 'all'],
    queryFn: () => getFundingHistory({ symbol, exchange, limit: 500 }),
    enabled: Boolean(symbol),
  })
}
