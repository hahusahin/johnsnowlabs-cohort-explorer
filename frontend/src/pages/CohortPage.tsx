import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { API_URL, ApiError } from '../api'
import PatientsTable from '../components/PatientsTable'
import { ErrorMessage } from '../components/Status'
import SummaryPanel from '../components/SummaryPanel'
import { summaryQueryOptions } from '../queries'
import { loadRecent } from '../recentCohorts'

export default function CohortPage() {
  const { cohortId = '' } = useParams()
  const name = loadRecent().find((cohort) => String(cohort.id) === cohortId)?.name
  // Same query as the summary panel (React Query shares it): a missing cohort is one message,
  // not one per panel.
  const summary = useQuery(summaryQueryOptions(cohortId))
  const missing = summary.error instanceof ApiError && summary.error.status === 404

  return (
    <div className="stack">
      <div className="row between">
        <div>
          <Link to="/">← New cohort</Link>
          <h1>{name ?? `Cohort #${cohortId}`}</h1>
        </div>
        {!missing && <a href={`${API_URL}/cohorts/${encodeURIComponent(cohortId)}/export`}>Download CSV</a>}
      </div>
      {missing ? (
        <ErrorMessage error={summary.error} />
      ) : (
        <>
          <SummaryPanel cohortId={cohortId} />
          <PatientsTable cohortId={cohortId} />
        </>
      )}
    </div>
  )
}
