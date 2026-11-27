import { Link, useParams } from 'react-router-dom'
import PatientsTable from '../components/PatientsTable'
import SummaryPanel from '../components/SummaryPanel'
import { loadRecent } from '../recentCohorts'

export default function CohortPage() {
  const { cohortId = '' } = useParams()
  const name = loadRecent().find((cohort) => String(cohort.id) === cohortId)?.name

  return (
    <div className="stack">
      <div>
        <Link to="/">← New cohort</Link>
        <h1>{name ?? `Cohort #${cohortId}`}</h1>
      </div>
      <SummaryPanel cohortId={cohortId} />
      <PatientsTable cohortId={cohortId} />
    </div>
  )
}
