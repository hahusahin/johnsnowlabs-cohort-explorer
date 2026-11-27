import { queryOptions } from '@tanstack/react-query'
import { getSummary } from './api'

export const summaryQueryOptions = (cohortId: string) =>
  queryOptions({ queryKey: ['cohort', cohortId, 'summary'], queryFn: () => getSummary(cohortId) })
