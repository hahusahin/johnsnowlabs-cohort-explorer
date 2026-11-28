import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { getPatients, SORT_COLUMNS } from '../api'
import type { ListParams, SortColumn } from '../api'
import { ErrorMessage, Loading } from './Status'

const PAGE_SIZES = [10, 25, 50, 100]

const COLUMNS: { label: string; sort?: SortColumn }[] = [
  { label: 'Patient', sort: 'patient_id' },
  { label: 'Sex', sort: 'sex' },
  { label: 'Born', sort: 'birth_date' },
  { label: 'Age at diagnosis', sort: 'age_at_index' },
  { label: 'First diagnosis', sort: 'index_date' },
  { label: 'Died' },
]

// Table state lives in the URL: the back button from a patient page returns to the same page,
// sort and search.
function useListParams(): [ListParams, (changes: Partial<ListParams>, replace?: boolean) => void] {
  const [search, setSearch] = useSearchParams()
  const page = Number(search.get('page'))
  const size = Number(search.get('size'))
  const sort = search.get('sort')
  const params: ListParams = {
    page: Number.isInteger(page) && page >= 1 ? page : 1,
    pageSize: PAGE_SIZES.includes(size) ? size : 25,
    sort: SORT_COLUMNS.find((column) => column === sort) ?? 'patient_id',
    order: search.get('order') === 'desc' ? 'desc' : 'asc',
    q: search.get('q') ?? '',
  }
  const update = (changes: Partial<ListParams>, replace = false) => {
    const next = { ...params, ...changes }
    setSearch(
      {
        page: String(next.page),
        size: String(next.pageSize),
        sort: next.sort,
        order: next.order,
        ...(next.q ? { q: next.q } : {}),
      },
      { replace },
    )
  }
  return [params, update]
}

export default function PatientsTable({ cohortId }: { cohortId: string }) {
  const [params, update] = useListParams()
  const { page, pageSize, sort, order, q } = params

  const patients = useQuery({
    queryKey: ['cohort', cohortId, 'patients', params],
    queryFn: () => getPatients(cohortId, params),
    placeholderData: keepPreviousData,
  })

  const [text, setText] = useState(q)
  const applied = useRef(q)
  const applySearch = useCallback(
    (value: string) => {
      applied.current = value
      update({ q: value, page: 1 }, true)
    },
    [update],
  )
  useEffect(() => {
    if (text.trim() === q) return
    const timer = setTimeout(() => applySearch(text.trim()), 300)
    return () => clearTimeout(timer)
  }, [text, q, applySearch])
  // q also changes through browser back/forward: show it, but not our own debounced write
  useEffect(() => {
    if (q !== applied.current) {
      applied.current = q
      setText(q)
    }
  }, [q])

  function sortBy(column: SortColumn) {
    update({ sort: column, order: sort === column && order === 'asc' ? 'desc' : 'asc', page: 1 })
  }

  const total = patients.data?.total ?? 0
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1
  const last = Math.min(page * pageSize, total)

  return (
    <section className="stack" aria-label="Patients">
      <div className="row between">
        <input
          type="search"
          className="search"
          placeholder="Search patient ID…"
          aria-label="Search patient ID"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <label className="row">
          <span className="muted">Rows per page</span>
          <select value={pageSize} onChange={(event) => update({ pageSize: Number(event.target.value), page: 1 })}>
            {PAGE_SIZES.map((size) => (
              <option key={size} value={size}>
                {size}
              </option>
            ))}
          </select>
        </label>
      </div>

      {patients.isPending && <Loading what="patients" />}
      {patients.isError && <ErrorMessage error={patients.error} />}

      {patients.data && (
        <>
          <div className={patients.isPlaceholderData ? 'table-wrap busy' : 'table-wrap'}>
            <table>
              <thead>
                <tr>
                  {COLUMNS.map(({ label, sort: column }) => (
                    <th
                      key={label}
                      aria-sort={
                        column && column === sort ? (order === 'asc' ? 'ascending' : 'descending') : undefined
                      }
                    >
                      {column ? (
                        <button type="button" className="sort" onClick={() => sortBy(column)}>
                          {label}
                          <span aria-hidden="true">{column === sort ? (order === 'asc' ? ' ▲' : ' ▼') : ''}</span>
                        </button>
                      ) : (
                        label
                      )}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {patients.data.items.map((row) => (
                  <tr key={row.patient_id}>
                    <td>
                      <Link to={`/patients/${encodeURIComponent(row.patient_id)}`}>{row.patient_id}</Link>
                    </td>
                    <td>{row.sex}</td>
                    <td>{row.birth_date}</td>
                    <td>{row.age_at_index}</td>
                    <td>{row.index_date}</td>
                    <td>{row.death_date ?? ''}</td>
                  </tr>
                ))}
                {patients.data.items.length === 0 && (
                  <tr>
                    <td colSpan={COLUMNS.length} className="muted">
                      {q ? `No patient ID contains “${q}”.` : 'No patients on this page.'}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="row between">
            <span className="muted">
              {first.toLocaleString()}–{last.toLocaleString()} of {total.toLocaleString()}
            </span>
            <div className="row">
              <button type="button" disabled={page <= 1} onClick={() => update({ page: page - 1 })}>
                Previous
              </button>
              <span>
                Page {page} of {pages.toLocaleString()}
              </span>
              <button type="button" disabled={page >= pages} onClick={() => update({ page: page + 1 })}>
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  )
}
