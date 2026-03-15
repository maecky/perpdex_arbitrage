import { useQuery } from '@tanstack/react-query'

import { getInstruments } from '../api'

export function useInstruments() {
  return useQuery({
    queryKey: ['instruments'],
    queryFn: getInstruments,
    staleTime: 5 * 60_000,
  })
}
