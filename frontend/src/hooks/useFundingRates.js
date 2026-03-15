import { useQuery } from '@tanstack/react-query'

import { getFundingLatest } from '../api'

export function useFundingRates() {
  return useQuery({
    queryKey: ['funding-latest'],
    queryFn: () => getFundingLatest(),
    refetchInterval: 30_000,
  })
}
