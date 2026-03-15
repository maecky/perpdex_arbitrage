import { useQuery } from '@tanstack/react-query'

import { getExchanges } from '../api'

export function useExchanges() {
  return useQuery({
    queryKey: ['exchanges'],
    queryFn: getExchanges,
    staleTime: 5 * 60_000,
  })
}
