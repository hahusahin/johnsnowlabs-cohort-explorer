-- Clean tables hold accepted rows only. Rejected rows live in import_rejects.
-- The importer rebuilds the clean tables inside one transaction (see journal: idempotent import).
-- `cohorts` is not touched by the importer: saved cohort definitions survive a re-import.

CREATE TABLE IF NOT EXISTS patients (
    patient_id  text PRIMARY KEY,
    birth_date  date NOT NULL,
    sex         char(1) NOT NULL CHECK (sex IN ('F', 'M')),
    death_date  date,
    CHECK (death_date IS NULL OR death_date >= birth_date)
);

CREATE TABLE IF NOT EXISTS conditions (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id   text NOT NULL REFERENCES patients (patient_id),
    code         text NOT NULL,              -- normalized: upper case, dot after 3rd char (E11.9)
    code_raw     text NOT NULL,              -- as typed in the source (E119, e11.9)
    code_system  text NOT NULL CHECK (code_system IN ('ICD10', 'SNOMED')),
    description  text,
    start_date   date NOT NULL,
    end_date     date,
    CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE TABLE IF NOT EXISTS medications (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id   text NOT NULL REFERENCES patients (patient_id),
    drug_name    text NOT NULL,              -- free text as typed in the source system
    start_date   date NOT NULL,
    end_date     date,
    CHECK (end_date IS NULL OR end_date >= start_date)
);

-- One drug name can map to several ingredients (Janumet = sitagliptin + metformin).
CREATE TABLE IF NOT EXISTS drug_ingredients (
    drug_name   text NOT NULL,
    ingredient  text NOT NULL,
    PRIMARY KEY (drug_name, ingredient)
);

CREATE TABLE IF NOT EXISTS lab_results (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id    text NOT NULL REFERENCES patients (patient_id),
    test_name     text NOT NULL,             -- standard name (hba1c), resolved at import
    test_name_raw text NOT NULL,             -- as typed in the source ('HBA1C ')
    value         numeric NOT NULL,          -- in the standard unit; for qualifier '<' it is the bound
    qualifier     text CHECK (qualifier IN ('<', '>')),
    unit          text NOT NULL,             -- standard unit after conversion
    value_raw     text NOT NULL,
    unit_raw      text NOT NULL,
    result_date   date NOT NULL
);

-- The "latest lab" lookup of the cohort engine runs once per candidate patient. Without this index
-- each lookup scans the whole table (the diabetes summary did not finish in 5 minutes); with it, it
-- is one index-only probe (about 0.15 s). Column order and sort direction match that query.
CREATE INDEX IF NOT EXISTS lab_results_latest_idx
    ON lab_results (patient_id, test_name, result_date DESC, value DESC);

-- Patient history (GET /patients/{id}) reads one patient's rows in date order. Measured on the full
-- data: 12.6 ms -> 0.4 ms (conditions) and 9.3 ms -> 0.15 ms (medications). The lab history is
-- already served by lab_results_latest_idx (patient_id is its first column).
CREATE INDEX IF NOT EXISTS conditions_patient_idx ON conditions (patient_id, start_date);
CREATE INDEX IF NOT EXISTS medications_patient_idx ON medications (patient_id, start_date);

CREATE TABLE IF NOT EXISTS import_rejects (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_file  text NOT NULL,              -- patients.csv, conditions.csv, ...
    source_row   integer NOT NULL,           -- line number in the file (header = 1)
    reason_code  text NOT NULL,              -- NO_RESULT, AFTER_DEATH, ...
    raw          jsonb NOT NULL              -- the original row, nothing repaired
);

CREATE TABLE IF NOT EXISTS cohorts (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL,
    definition  jsonb NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
