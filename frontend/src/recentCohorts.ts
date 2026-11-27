// The API has no "list cohorts" endpoint, so the browser remembers the cohorts saved from here.

const KEY = 'recentCohorts'

export type RecentCohort = { id: number; name: string }

export function loadRecent(): RecentCohort[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    if (!Array.isArray(parsed)) return []
    return parsed.filter(
      (c): c is RecentCohort => typeof c?.id === 'number' && typeof c?.name === 'string',
    )
  } catch {
    return []
  }
}

export function rememberCohort(cohort: RecentCohort): void {
  const next = [cohort, ...loadRecent().filter((c) => c.id !== cohort.id)].slice(0, 10)
  try {
    localStorage.setItem(KEY, JSON.stringify(next))
  } catch {
    // storage blocked or full: the cohort is saved on the server, only the shortcut is lost
  }
}
