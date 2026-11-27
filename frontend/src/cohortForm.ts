import { z } from 'zod'
import { OPERATORS } from './api'
import type { CohortDefinition, Criterion } from './api'

// Number inputs are kept as strings in the form (an empty box is "", not NaN) and checked here.
// The rules mirror the backend models (backend/app/cohorts/definition.py); the server stays the
// final judge and its errors are shown too.

// `include_subcodes` only exists for ICD-10; the form hides the box for SNOMED and `toDefinition`
// never sends it there, so the user cannot build the combination the backend refuses.
const codeSchema = z.object({
  system: z.enum(['ICD10', 'SNOMED']),
  code: z.string().trim().min(1, 'Code is required'),
  include_subcodes: z.boolean(),
})

export const formSchema = z
  .object({
    name: z.string().trim().min(1, 'Name is required'),
    codes: z.array(codeSchema).min(1, 'Add at least one code'),
    age: z.object({ enabled: z.boolean(), min: z.string(), max: z.string() }),
    drug: z.object({
      enabled: z.boolean(),
      ingredient: z.string(),
      min_days: z.string(),
      max_days: z.string(),
    }),
    lab: z.object({
      enabled: z.boolean(),
      test: z.string(),
      operator: z.enum(OPERATORS),
      value: z.string(),
    }),
  })
  .superRefine((form, ctx) => {
    const fail = (path: (string | number)[], message: string) =>
      ctx.addIssue({ code: 'custom', path, message })
    const isInt = (text: string) => /^-?\d+$/.test(text.trim())

    if (form.age.enabled) {
      const { min, max } = form.age
      if (!isInt(min) || Number(min) < 0 || Number(min) > 150) fail(['age', 'min'], 'Whole number from 0 to 150')
      if (!isInt(max) || Number(max) < 0 || Number(max) > 150) fail(['age', 'max'], 'Whole number from 0 to 150')
      if (isInt(min) && isInt(max) && Number(min) > Number(max)) fail(['age', 'min'], 'Must not be above the maximum')
    }
    if (form.drug.enabled) {
      const { ingredient, min_days, max_days } = form.drug
      if (!ingredient.trim()) fail(['drug', 'ingredient'], 'Ingredient is required')
      if (!isInt(min_days)) fail(['drug', 'min_days'], 'Whole number of days')
      if (!isInt(max_days)) fail(['drug', 'max_days'], 'Whole number of days')
      if (isInt(min_days) && isInt(max_days) && Number(min_days) > Number(max_days)) {
        fail(['drug', 'min_days'], 'Must not be above the maximum')
      }
    }
    if (form.lab.enabled) {
      const { test, value } = form.lab
      if (!test.trim()) fail(['lab', 'test'], 'Test name is required')
      if (value.trim() === '' || !Number.isFinite(Number(value))) fail(['lab', 'value'], 'Enter a number')
    }
  })

export type FormValues = z.infer<typeof formSchema>

// The first cohort of the task: a good starting point and a worked example.
export const defaultValues: FormValues = {
  name: 'T2D, metformin within 90 days, HbA1c above 7.0',
  codes: [
    { system: 'ICD10', code: 'E11', include_subcodes: true },
    { system: 'SNOMED', code: '44054006', include_subcodes: false },
  ],
  age: { enabled: true, min: '40', max: '65' },
  drug: { enabled: true, ingredient: 'metformin', min_days: '0', max_days: '90' },
  lab: { enabled: true, test: 'HbA1c', operator: '>', value: '7.0' },
}

/** Call only with values that passed `formSchema`. */
export function toDefinition(form: FormValues): CohortDefinition {
  const criteria: Criterion[] = []
  if (form.age.enabled) {
    criteria.push({ type: 'age_at_index', min: Number(form.age.min), max: Number(form.age.max) })
  }
  if (form.drug.enabled) {
    criteria.push({
      type: 'drug_start_after_index',
      ingredient: form.drug.ingredient.trim(),
      min_days: Number(form.drug.min_days),
      max_days: Number(form.drug.max_days),
    })
  }
  if (form.lab.enabled) {
    criteria.push({
      type: 'latest_lab',
      test: form.lab.test.trim(),
      operator: form.lab.operator,
      value: Number(form.lab.value),
    })
  }
  return {
    name: form.name.trim(),
    index_event: {
      source: 'conditions',
      codes: form.codes.map((c) => ({
        system: c.system,
        code: c.code.trim(),
        include_subcodes: c.system === 'ICD10' && c.include_subcodes,
      })),
      pick: 'first',
    },
    criteria,
  }
}
