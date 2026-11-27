import type { PatientHistory } from './api'

export type TimelineKind = 'Diagnosis' | 'Drug' | 'Lab'

export type TimelineEvent = {
  date: string
  kind: TimelineKind
  title: string
  detail: string
}

/** One list in date order. The three history lists come sorted; ties keep diagnosis, drug, lab. */
export function buildTimeline(history: PatientHistory): TimelineEvent[] {
  const events: TimelineEvent[] = [
    ...history.conditions.map((c): TimelineEvent => ({
      date: c.start_date,
      kind: 'Diagnosis',
      title: `${c.code} (${c.code_system})`,
      detail: [c.description, c.end_date ? `until ${c.end_date}` : null].filter(Boolean).join(', '),
    })),
    ...history.medications.map((m): TimelineEvent => ({
      date: m.start_date,
      kind: 'Drug',
      title: m.drug_name,
      detail: [
        m.ingredients.length ? `ingredients: ${m.ingredients.join(' + ')}` : null,
        m.end_date ? `until ${m.end_date}` : null,
      ]
        .filter(Boolean)
        .join(', '),
    })),
    ...history.labs.map((l): TimelineEvent => ({
      date: l.result_date,
      kind: 'Lab',
      title: l.test_name,
      detail:
        `${l.qualifier ?? ''}${l.value} ${l.unit}` +
        (l.unit_raw.trim() !== l.unit ? ` (source: ${l.value_raw} ${l.unit_raw})` : ''),
    })),
  ]
  // Array.prototype.sort is stable, so equal dates keep the order above.
  return events.sort((a, b) => a.date.localeCompare(b.date))
}
