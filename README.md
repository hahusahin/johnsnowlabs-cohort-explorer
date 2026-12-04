# Patient Cohort Explorer

A Python API (FastAPI, PostgreSQL) and a React screen. They load the fake patient CSVs, clean them, and find groups of patients (cohorts) that match rules written as JSON. The code review for Part 3 is in [REVIEW.md](REVIEW.md).

## How to Run It

You only need Docker. No `.env` file and no secrets: the database password is a local default (`cohort`) and all data is fake.

```bash
docker compose up --build -d                  # 1. database, API and UI (first build takes a few minutes)
docker compose exec api python -m app.importer --as-of 2026-11-28  # 2. load the CSVs (about 30 s), prints the reject summary
```

3. Open **http://localhost:3000**. The form is already filled with the task's diabetes cohort: press save and you get 1,273 patients. The cohort page also has a Download CSV link for the whole cohort. The API is on http://localhost:8000/docs.

`--as-of` is the date after which an event counts as "in the future" and is rejected; fixing it gives the same database on any day.

Ports 3000, 8000 and 5432 must be free. Stop with `docker compose down` (add `-v` to also delete the database).

Tests (need `uv` and the database running): `cd backend && uv run pytest`. There are 272, and they create their own `cohort_test` database.

## Data Problems I Found and How I Handled Them

I first looked through the CSVs myself, then went through them in detail with the AI's help, in two rounds, before I wrote the importer. The decisions on each problem were discussed and made together. When I could not know which field was wrong, I **rejected the row instead of repairing it**. Every rejected row is stored in the `import_rejects` table with a reason code (27,697 rows on the real data). Running the importer twice gives the same database. The most important problems come first:

| Problem | How I handled it |
|---|---|
| **Dates in two formats**, `2026-11-20` and `06/07/2026` | The first number in a slash date is never above 12, while the second often is, so I concluded the format is MM/DD/YYYY. |
| **Death date before birth date** (21 patients) | I rejected the patient and all their rows. I cannot tell which of the two dates is wrong, and birth date drives the age rule. |
| **Impossible event dates**: after death (about 9,400 rows), before birth, in the future, end before start | I rejected each row with its own reason code. This changes the "first diagnosis" of 56 patients, so I always compute it from accepted rows only. |
| **HbA1c in `%` and `mmol/mol`**, and the lab test name written four ways (`HBA1C `, `Glycated haemoglobin`, ...) | I normalised the name, converted mmol/mol to % (`0.0915 * x + 2.15`, one decimal) and kept the raw value and unit. |
| **Non-numeric HbA1c results**: `pending`, empty, `<5.0` | I rejected `pending` and empty. I kept `<5.0` as 5.0 with a `<` qualifier: dropping it would let an older, higher result become the "most recent". |
| **Same diagnosis, many spellings**: `E11.9`, `e11.9`, `E119`; ICD-10 and SNOMED | I normalised the format, kept the raw code, and made the rule match both code systems. |
| **Free-text drug names** (`Glucophage`, `METFORMIN 1000 MG TAB`, `Janumet 50/1000`) | I mapped the whole name to its active ingredients. Janumet became sitagliptin and metformin. No substring matching. |
| **Duplicates** (about 16,000 exact copies) | I removed exact copies after normalising. I kept conflicting ones (same lab result day, different value); the same-day rule below handles them. |
| **Look-alike codes** `E10.9`, `E13.9`, `E16.2` | Not a data fix: the engine must match `E11` and `E11.*` only. Each one has a test. |

Smaller problems (CRLF line endings, truncated lines, unknown HbA1c units) are handled and covered by tests too.

## Unclear Rules: My Choices and Why

| Rule wording | My choice | Why |
|---|---|---|
| "Started metformin within 90 days after" | A metformin record starting 0 to 90 days after the diagnosis date, both ends included | Dates have no time of day, and treatment often starts at the diagnosis visit; excluding day 0 would drop 86 of the 1,273 patients. I do not require it to be the first metformin ever: in this data no cohort member has an earlier record. |
| "Most recent HbA1c above 7.0%" | Strictly above, after conversion to %. Several results on the same day: the highest. No HbA1c at all: not in the cohort | The highest value does not lose a borderline patient. 53 mmol/mol is 7.0, so it is not above. |
| "First diagnosed" | Earliest start date among accepted rows; if an earlier row was rejected, the patient stays | The alternative is to drop these patients, because their real first date is uncertain. I kept them: a valid row still proves the diagnosis. The risk is that the real first date was earlier. |
| "Aged 40 to 65 when first diagnosed" | Age in completed years on the first diagnosis date; both 40 and 65 included | Completed years is how age is normally counted, so a patient of 65 years and 11 months is 65. "To 65" reads as including 65. |
| Deceased patients | They stay in the results | No rule excludes them. |

The summary's age bands use the same age as the rule (at diagnosis): 40-49, 50-59, 60-69.

## How I Used AI

I used Claude Code for all the code, tests and documents. I wrote no code by hand, but I read every change before each commit, argued with it, and sent things back. The data analysis was a long discussion, not a delegation. I also ran `/code-review` (also AI) over the whole code and fixed the real findings.

**Where the AI was wrong or weak**
- At first the AI looked for HbA1c in the lab file with a text pattern (`a1c|hba`). I asked whether the same test could also appear under a completely different name, and whether a pattern was enough. I did not say which name. On a second look it listed all distinct lab test names and found `Glycated haemoglobin` (6,421 rows, about 11% of all HbA1c results), which the pattern had missed. Without it, some patients' "most recent HbA1c" would have been wrong. Since then, for free-text columns we list the distinct values first and write the match after.
- 21 patients have a death date before their birth date. The AI found them, but proposed keeping these patients and setting the death date to NULL, so the rows that depend on them would not be orphaned. I objected: maybe the birth date is the wrong one, and we cannot know. So we reject those 21 patients and all their rows instead of guessing.

**Where I decided against it**
- AI wrote reject reasons as hard-coded strings; I asked for a `Reason` enum, so a typo becomes an error.
- AI offered "include sub-codes" for SNOMED and then showed an error when someone ticked it. I had it removed from the form instead of explaining it afterwards.

## What I Would Do With One More Day

1. I would calculate the cohort once per request. Today the patient list runs the same heavy query twice, once for the total and once for the page. I would also add a connection pool, so that a request does not open a new database connection.
2. I would add OR and NOT to the JSON rules, and drug classes ("any statin"). The JSON format can grow without breaking cohorts that are already saved.
3. I would replace my hand-written drug name list with a real drug vocabulary (RxNorm).
4. I would add a `GET /vocabulary` endpoint with the drug ingredients, lab test names and diagnosis codes that exist in the data, and let the user pick from them in the form. Today a typo like `ldl cholester` gives 0 patients and no error.
5. I would add `GET /cohorts` (list) and `GET /cohorts/{id}`, and a start page that shows the saved cohorts from the server. Today only the browser remembers them, in its local storage.
6. I would add tests for the form validation in the frontend.

## How I Worked

- **Data first.** I looked at the data and decided what to do with each problem before writing code. Clean rows go to the clean tables, rejected rows to `import_rejects`; cleaning is plain Python (testable without a database) and the load is one transaction.
- **Rules as JSON, compiled to SQL.** A cohort is one `index_event` plus a list of `criteria` joined with AND. The engine validates the JSON (pydantic), maps names through an allowlist, and builds one query where values are always parameters. A cohort with another disease, drug, lab test or time window changes JSON values only. Examples: `backend/tests/sample_cohorts.py`.
- **Raw SQL, no ORM, no async.** The work is query-heavy and the SQL is generated from JSON, so an ORM would not help. Time is spent inside the database, so async would not help either. The price is that I guard SQL injection myself (parameters for values, allowlist for names).
- **Measure before indexing.** I added no index at first. On the full data the summary did not finish in 5 minutes; `EXPLAIN` showed a full scan of `lab_results` for every candidate patient. One index on `lab_results` brought it to about 0.2 s (`curl` on my laptop: summary 0.21 s, first patient page 0.21 s). I tried other indexes and dropped them: no gain.
- **Tests with the code.** Each data problem has a test, and I broke the SQL on purpose a few times to check that the tests fail when they should.
