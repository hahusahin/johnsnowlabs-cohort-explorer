# Review of `feature/cohort-csv-export`

I reviewed the CSV export branch (`review/app/export.py`, the router line in `main.py`, and `review/tests/test_export.py`) against the existing endpoints, `auth.py` and `schema.sql`. I did not change the PR code. To check my main points I ran the PR's functions against an in-memory SQLite database built from `schema.sql`.

## Summary

The export works when everything goes right, but I would not merge it as it is. There are several problems, and two of them are about safety. The single test cannot catch any of them. I would fix points 1 to 5 before merging; 6 to 8 can follow.

**Fix before merging**

1. **SQL injection** in the sort parameters: they are pasted into the query.
2. **No login or role check in the new endpoint**, while the file contains patient names.
3. **Errors are hidden**: any failure returns 200 and a file with only the header.
4. **Unknown cohort** gives 200 and an empty file instead of 404.
5. **Wrong age** for anyone whose birthday has not happened yet this year.

**Can follow**

6. **Not really streaming**: the docstring promises something the code does not do.
7. **Formula injection**: a name starting with `=` runs as a formula in Excel.
8. **The test is too weak**: the database part is mocked, so it proves almost nothing.

The first group is security holes or wrong or hidden results today. In the second group the output is correct today. Tests for 1 to 5 should be written together with their fixes.

## Findings

### 1. SQL injection in `sort_by` and `order`

- **Where:** `review/app/export.py` line 37 (`fetch_members` builds `ORDER BY` with an f-string); lines 65-66 and 74 (`export_cohort` takes the query parameters and passes them straight in).
- **Problem:** Placeholders only protect values, not column names or `asc`/`desc`. The parameter description lists three allowed columns, but nothing checks it. The caller decides part of the SQL. A sub-query in `sort_by` lets them read any table. I see this as the most serious point in the PR.
- **Fix:** Accept only fixed values (`Literal` types) and map each one to the real column in code, so the SQL only contains text the code wrote. Add a test with a hostile `sort_by`.

### 2. No authentication or role check in new endpoint

- **Where:** `review/app/export.py` lines 62-68 (`export_cohort` has no `require_role` dependency) and `review/app/main.py` line 10 (router added without one). Every endpoint in `main.py` has `require_role("researcher")`.
- **Problem:** The new route is open, and the file has first name, last name and birth date for every member. Anyone who can reach the service can download a whole cohort by trying ids 1, 2, 3.
- **Fix:** I would add `Depends(require_role("researcher"))` to `export_cohort`, like the other endpoints. Add tests for 401 and 403.

### 3. Errors are hidden behind a 200

- **Where:** `review/app/export.py` lines 73-78 (the `try/except Exception` in `export_cohort`).
- **Problem:** If anything fails, the code logs it and returns status 200 with only the header row. The researcher cannot tell "no patients match" from "the export broke". They may take decisions from an empty file.
- **Fix:** Remove the broad `try/except` and let FastAPI return a 500. Add a test where the query fails.

### 4. Unknown cohort returns 200

- **Where:** `review/app/export.py` lines 30-39 (`fetch_members` never checks that the cohort exists).
- **Problem:** `/cohorts/999/export` returns just the header. An empty cohort and a wrong id look the same, just like in point 3.
- **Fix:** Look the cohort up first and return 404. (Side note, outside this PR: the 404 check in the existing `/count` endpoint can never fire, because `COUNT(*)` always returns a row. Better not to copy it.)

### 5. Wrong age

- **Where:** `review/app/export.py` lines 24-27 (`calculate_age` returns current year minus birth year), used on line 54.
- **Problem:** The birthday is ignored. For a patient born 15 December 1970, the export shows 56 today, but the real age is 55. In a study export, age limits such as 40 to 65 decide who is included.
- **Fix:** Subtract one year if the birthday has not happened yet this year. Test the days around a birthday.

### 6. It does not really stream

- **Where:** `review/app/export.py` lines 69-72 (docstring), 80-81 (`StreamingResponse(iter([content]))`), 39 (`fetchall`) and 42-59 (`build_csv`).
- **Problem:** All rows are loaded with `fetchall`, the whole text is built in memory, and `iter([content])` sends it as one single chunk. It is a normal response with a wrapper. Memory grows with cohort size, and the docstring says otherwise.
- **Fix:** I would either use a plain response and correct the docstring, or stream for real. If streaming, check the cohort and the parameters before sending the first byte, because the status code cannot change afterwards.

### 7. Formula injection in the CSV

- **Where:** `review/app/export.py` lines 48-58 (`build_csv` writes the text columns unchanged).
- **Problem:** A value that starts with `=`, `+`, `-` or `@` is run as a formula when the file is opened in Excel. The module says the file is meant for Excel. I confirmed that a last name `=HYPERLINK(...)` goes into the file as it is. A bad name in the data can send other cells of the sheet to a third party.
- **Fix:** Put a single quote in front of text values that start with those characters. Add a test with such a name.

### 8. The test proves very little

- **Where:** `review/tests/test_export.py`: the override on line 21, the mock on line 22, the single test on lines 20-28.
- **Problem:** `fetch_members` is mocked, so the SQL, the join and the sorting never run, and the test passes with the injection in place. The dependency override is also never removed, so it leaks into other tests. The problems above would all pass CI.
- **Fix:** Test against an in-memory SQLite database created from `schema.sql`, remove the override after each test, and add tests for the cases in points 1 to 7.
