import { Link, Route, Routes } from 'react-router-dom'
import CohortPage from './pages/CohortPage'
import NewCohortPage from './pages/NewCohortPage'
import PatientPage from './pages/PatientPage'

export default function App() {
  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">
          Cohort Explorer
        </Link>
        <span className="muted">fake data only</span>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<NewCohortPage />} />
          <Route path="/cohorts/:cohortId" element={<CohortPage />} />
          <Route path="/patients/:patientId" element={<PatientPage />} />
          <Route
            path="*"
            element={
              <p>
                Page not found. <Link to="/">Back to start</Link>
              </p>
            }
          />
        </Routes>
      </main>
    </>
  )
}
