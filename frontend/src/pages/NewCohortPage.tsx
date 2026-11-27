import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { useFieldArray, useForm, useWatch } from 'react-hook-form'
import { Link, useNavigate } from 'react-router-dom'
import { createCohort, OPERATORS } from '../api'
import { defaultValues, formSchema, toDefinition } from '../cohortForm'
import type { FormValues } from '../cohortForm'
import { ErrorMessage } from '../components/Status'
import { loadRecent, rememberCohort } from '../recentCohorts'

function FieldError({ message }: { message?: string }) {
  return message ? <span className="field-error">{message}</span> : null
}

export default function NewCohortPage() {
  const navigate = useNavigate()
  const {
    register,
    control,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormValues>({ resolver: zodResolver(formSchema), defaultValues })
  const codes = useFieldArray({ control, name: 'codes' })

  const save = useMutation({
    mutationFn: (values: FormValues) => createCohort(toDefinition(values)),
    onSuccess: (cohort) => {
      rememberCohort({ id: cohort.id, name: cohort.name })
      navigate(`/cohorts/${cohort.id}`)
    },
  })

  const recent = loadRecent()
  const watchedCodes = useWatch({ control, name: 'codes' })
  const ageOn = useWatch({ control, name: 'age.enabled' })
  const drugOn = useWatch({ control, name: 'drug.enabled' })
  const labOn = useWatch({ control, name: 'lab.enabled' })

  return (
    <div className="stack">
      {recent.length > 0 && (
        <section className="card stack">
          <h2>Cohorts you saved here</h2>
          <ul>
            {recent.map((cohort) => (
              <li key={cohort.id}>
                <Link to={`/cohorts/${cohort.id}`}>{cohort.name}</Link>{' '}
                <span className="muted">#{cohort.id}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <h1>Build a cohort</h1>
      <p className="muted">
        A patient is in the cohort when they have the diagnosis below and meet every criterion
        you switch on. Everything is measured from the patient's <strong>first</strong> matching
        diagnosis (the index date).
      </p>

      <form className="stack" onSubmit={handleSubmit((values) => save.mutate(values))} noValidate>
        <label className="field">
          <span>Name</span>
          <input {...register('name')} />
          <FieldError message={errors.name?.message} />
        </label>

        <fieldset className="card stack">
          <legend>Diagnosis (any of these codes)</legend>
          {codes.fields.map((field, index) => (
            <div key={field.id} className="row">
              <select {...register(`codes.${index}.system`)} aria-label="Code system">
                <option value="ICD10">ICD-10</option>
                <option value="SNOMED">SNOMED</option>
              </select>
              <input
                {...register(`codes.${index}.code`)}
                aria-label="Code"
                placeholder="E11 or 44054006"
              />
              {watchedCodes[index]?.system === 'ICD10' && (
                <label className="check">
                  <input type="checkbox" {...register(`codes.${index}.include_subcodes`)} />
                  include sub-codes (E11.9 …)
                </label>
              )}
              <button
                type="button"
                className="link-button"
                disabled={codes.fields.length === 1}
                onClick={() => codes.remove(index)}
              >
                Remove
              </button>
              <FieldError message={errors.codes?.[index]?.code?.message} />
            </div>
          ))}
          <FieldError message={errors.codes?.root?.message ?? errors.codes?.message} />
          <div>
            <button
              type="button"
              onClick={() => codes.append({ system: 'ICD10', code: '', include_subcodes: false })}
            >
              Add another code
            </button>
          </div>
        </fieldset>

        <fieldset className="card stack">
          <legend>Criteria (all must match)</legend>

          <div className="stack">
            <label className="check">
              <input type="checkbox" {...register('age.enabled')} />
              Age at the diagnosis date
            </label>
            {ageOn && (
              <div className="row indent">
                <label className="field narrow">
                  <span>From</span>
                  <input inputMode="numeric" {...register('age.min')} />
                  <FieldError message={errors.age?.min?.message} />
                </label>
                <label className="field narrow">
                  <span>To (inclusive)</span>
                  <input inputMode="numeric" {...register('age.max')} />
                  <FieldError message={errors.age?.max?.message} />
                </label>
              </div>
            )}
          </div>

          <div className="stack">
            <label className="check">
              <input type="checkbox" {...register('drug.enabled')} />
              Started a drug after the diagnosis
            </label>
            {drugOn && (
              <div className="row indent">
                <label className="field">
                  <span>Active ingredient</span>
                  <input {...register('drug.ingredient')} />
                  <FieldError message={errors.drug?.ingredient?.message} />
                </label>
                <label className="field narrow">
                  <span>Earliest day</span>
                  <input inputMode="numeric" {...register('drug.min_days')} />
                  <FieldError message={errors.drug?.min_days?.message} />
                </label>
                <label className="field narrow">
                  <span>Latest day</span>
                  <input inputMode="numeric" {...register('drug.max_days')} />
                  <FieldError message={errors.drug?.max_days?.message} />
                </label>
              </div>
            )}
          </div>

          <div className="stack">
            <label className="check">
              <input type="checkbox" {...register('lab.enabled')} />
              Most recent lab result
            </label>
            {labOn && (
              <div className="row indent">
                <label className="field">
                  <span>Test</span>
                  <input {...register('lab.test')} />
                  <FieldError message={errors.lab?.test?.message} />
                </label>
                <label className="field narrow">
                  <span>Is</span>
                  <select {...register('lab.operator')}>
                    {OPERATORS.map((op) => (
                      <option key={op} value={op}>
                        {op}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field narrow">
                  <span>Value</span>
                  <input inputMode="decimal" {...register('lab.value')} />
                  <FieldError message={errors.lab?.value?.message} />
                </label>
              </div>
            )}
          </div>
        </fieldset>

        {save.error && <ErrorMessage error={save.error} />}

        <div className="row">
          <button type="submit" className="primary" disabled={save.isPending}>
            {save.isPending ? 'Saving…' : 'Save cohort and show patients'}
          </button>
          <button type="button" onClick={() => reset(defaultValues)}>
            Reset to the diabetes example
          </button>
        </div>
      </form>
    </div>
  )
}
