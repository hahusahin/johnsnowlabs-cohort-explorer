import { useQuery } from '@tanstack/react-query'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { getPatient } from '../api'
import type { PatientHistory } from '../api'
import { ErrorMessage, Loading } from '../components/Status'
import { buildTimeline } from '../timeline'

export default function PatientPage() {
  const { patientId = '' } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const patient = useQuery({ queryKey: ['patient', patientId], queryFn: () => getPatient(patientId) })

  // "default" means the page was opened directly, so there is nothing to go back to.
  const back = () => (location.key === 'default' ? navigate('/') : navigate(-1))

  return (
    <div className="stack">
      <div>
        <button type="button" className="link-button" onClick={back}>
          ← Back
        </button>
        <h1>Patient {patientId}</h1>
      </div>

      {patient.isPending && <Loading what="patient" />}
      {patient.isError && <ErrorMessage error={patient.error} />}

      {patient.data && <History history={patient.data} />}
    </div>
  )
}

function History({ history }: { history: PatientHistory }) {
  const events = buildTimeline(history)
  return (
    <>
      <dl className="card facts">
        <div>
          <dt>Sex</dt>
          <dd>{history.sex}</dd>
        </div>
        <div>
          <dt>Born</dt>
          <dd>{history.birth_date}</dd>
        </div>
        <div>
          <dt>Died</dt>
          <dd>{history.death_date ?? '—'}</dd>
        </div>
        <div>
          <dt>Records</dt>
          <dd>
            {history.conditions.length} diagnoses, {history.medications.length} drugs, {history.labs.length} labs
          </dd>
        </div>
      </dl>

      <section className="stack">
        <h2>History, oldest first</h2>
        {events.length === 0 ? (
          <p className="muted">No records for this patient.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Type</th>
                  <th>What</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {events.map((event, index) => (
                  <tr key={index}>
                    <td>{event.date}</td>
                    <td>
                      <span className={`tag tag-${event.kind.toLowerCase()}`}>{event.kind}</span>
                    </td>
                    <td>{event.title}</td>
                    <td className="muted">{event.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}
