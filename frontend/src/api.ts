// Types mirror the backend responses (backend/app/api/*.py). Dates arrive as ISO strings,
// lab values as decimal strings (the backend serialises Decimal that way).

export const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export const OPERATORS = ['>', '>=', '<', '<=', '='] as const
export type Operator = (typeof OPERATORS)[number]

export type CodeMatch = {
  system: 'ICD10' | 'SNOMED'
  code: string
  include_subcodes: boolean
}

export type Criterion =
  | { type: 'age_at_index'; min: number; max: number }
  | { type: 'drug_start_after_index'; ingredient: string; min_days: number; max_days: number }
  | { type: 'latest_lab'; test: string; operator: Operator; value: number }

export type CohortDefinition = {
  name: string
  index_event: { source: 'conditions'; codes: CodeMatch[]; pick: 'first' }
  criteria: Criterion[]
}

export type SavedCohort = {
  id: number
  name: string
  definition: CohortDefinition
  created_at: string
}

export const SORT_COLUMNS = ['patient_id', 'sex', 'birth_date', 'index_date', 'age_at_index'] as const
export type SortColumn = (typeof SORT_COLUMNS)[number]
export type SortOrder = 'asc' | 'desc'

export type ListParams = {
  page: number
  pageSize: number
  sort: SortColumn
  order: SortOrder
  q: string
}

export type PatientRow = {
  patient_id: string
  sex: 'F' | 'M'
  birth_date: string
  death_date: string | null
  index_date: string
  age_at_index: number
}

export type PatientList = {
  total: number
  page: number
  page_size: number
  items: PatientRow[]
}

export type CohortSummary = {
  total: number
  by_sex: Record<string, number>
  by_age_band: Record<string, number>
}

export type Condition = {
  code: string
  code_system: 'ICD10' | 'SNOMED'
  description: string | null
  start_date: string
  end_date: string | null
}

export type Medication = {
  drug_name: string
  ingredients: string[]
  start_date: string
  end_date: string | null
}

export type Lab = {
  test_name: string
  value: string
  qualifier: '<' | '>' | null
  unit: string
  value_raw: string
  unit_raw: string
  result_date: string
}

export type PatientHistory = {
  patient_id: string
  sex: 'F' | 'M'
  birth_date: string
  death_date: string | null
  conditions: Condition[]
  medications: Medication[]
  labs: Lab[]
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

type Issue = { loc?: (string | number)[]; msg?: string }

async function errorMessage(res: Response): Promise<string> {
  let body: { detail?: string | Issue[] }
  try {
    body = await res.json()
  } catch {
    return `Request failed (${res.status})`
  }
  const { detail } = body
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((issue) => {
        const where = (issue.loc ?? []).filter((part) => part !== 'body').join('.')
        return where ? `${where}: ${issue.msg}` : String(issue.msg)
      })
      .join('\n')
  }
  return `Request failed (${res.status})`
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, init)
  } catch {
    throw new ApiError(0, `Cannot reach the API at ${API_URL}. Is the backend running?`)
  }
  if (!res.ok) throw new ApiError(res.status, await errorMessage(res))
  return res.json() as Promise<T>
}

export function createCohort(definition: CohortDefinition): Promise<SavedCohort> {
  return request('/cohorts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(definition),
  })
}

export function getSummary(cohortId: string): Promise<CohortSummary> {
  return request(`/cohorts/${encodeURIComponent(cohortId)}/summary`)
}

export function getPatients(cohortId: string, params: ListParams): Promise<PatientList> {
  const query = new URLSearchParams({
    page: String(params.page),
    page_size: String(params.pageSize),
    sort: params.sort,
    order: params.order,
  })
  if (params.q) query.set('q', params.q)
  return request(`/cohorts/${encodeURIComponent(cohortId)}/patients?${query}`)
}

export function getPatient(patientId: string): Promise<PatientHistory> {
  return request(`/patients/${encodeURIComponent(patientId)}`)
}
