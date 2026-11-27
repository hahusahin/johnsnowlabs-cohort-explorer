import { useQuery } from '@tanstack/react-query'
import { getSummary } from '../api'
import { ErrorMessage, Loading } from './Status'

function Bars({ title, counts, total }: { title: string; counts: Record<string, number>; total: number }) {
  return (
    <div>
      <h3>{title}</h3>
      <ul className="bars">
        {Object.entries(counts).map(([label, count]) => (
          <li key={label}>
            <span className="bar-label">{label}</span>
            <span className="bar-track">
              <span className="bar-fill" style={{ width: `${total ? (count / total) * 100 : 0}%` }} />
            </span>
            <span className="bar-count">
              {count.toLocaleString()} <span className="muted">({total ? Math.round((count / total) * 100) : 0}%)</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function SummaryPanel({ cohortId }: { cohortId: string }) {
  const summary = useQuery({ queryKey: ['cohort', cohortId, 'summary'], queryFn: () => getSummary(cohortId) })

  if (summary.isPending) return <Loading what="summary" />
  if (summary.isError) return <ErrorMessage error={summary.error} />

  const { total, by_sex, by_age_band } = summary.data
  return (
    <section className="card summary" aria-label="Cohort summary">
      <div>
        <div className="big-number">{total.toLocaleString()}</div>
        <div className="muted">patients in the cohort</div>
      </div>
      {total > 0 && (
        <>
          <Bars title="By sex" counts={by_sex} total={total} />
          <Bars title="By age at diagnosis" counts={by_age_band} total={total} />
        </>
      )}
    </section>
  )
}
