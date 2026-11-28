import csv
import io
from datetime import date

from app.cohorts.builder import compile_cohort
from app.cohorts.definition import CohortDefinition
from app.cohorts.export import COLUMNS, csv_cell, export_csv
from tests.cohort_helpers import add_patient
from tests.sample_cohorts import diabetes


def export(client) -> list[list[str]]:
    cohort_id = client.post("/cohorts", json=diabetes()).json()["id"]
    response = client.get(f"/cohorts/{cohort_id}/export")
    assert response.status_code == 200
    return list(csv.reader(io.StringIO(response.text)))


def test_unknown_cohort_is_404_not_an_empty_file(client):
    assert client.get("/cohorts/999/export").status_code == 404


def test_invalid_cohort_id_is_422(client):
    assert client.get("/cohorts/0/export").status_code == 422
    assert client.get("/cohorts/99999999999999999999/export").status_code == 422


def test_empty_cohort_is_a_header_only_file(client):
    assert export(client) == [list(COLUMNS)]


def test_file_headers_name_the_download(client):
    cohort_id = client.post("/cohorts", json=diabetes()).json()["id"]

    response = client.get(f"/cohorts/{cohort_id}/export")

    assert response.headers["content-type"].startswith("text/csv")
    assert (
        response.headers["content-disposition"] == f'attachment; filename="cohort-{cohort_id}.csv"'
    )


def test_rows_are_members_only_in_patient_id_order(client, db):
    add_patient(db, "b")
    add_patient(db, "a", birth=date(1975, 3, 1))
    add_patient(db, "outside", labs=(("6.0", date(2021, 1, 1), None),))

    rows = export(client)

    assert rows == [
        list(COLUMNS),
        ["a", "F", "1975-03-01", "", "2020-01-01", "44"],
        ["b", "F", "1970-01-01", "", "2020-01-01", "50"],
    ]


def test_age_is_at_the_index_date_and_waits_for_the_birthday(client, db):
    add_patient(db, "p", birth=date(1970, 6, 15))

    assert export(client)[1][5] == "49"


def test_death_date_is_written_when_present(client, db):
    add_patient(db, "p")
    db.execute("UPDATE patients SET death_date = '2023-05-06' WHERE patient_id = 'p'")

    assert export(client)[1][3] == "2023-05-06"


def test_text_that_starts_like_a_formula_is_quoted(client, db):
    add_patient(db, "=HYPERLINK(1)")

    assert export(client)[1][0] == "'=HYPERLINK(1)"


def test_csv_cell_quotes_every_formula_start_and_leaves_numbers_alone():
    for start in ("=", "+", "-", "@", "\t", "\r"):
        assert csv_cell(f"{start}x") == f"'{start}x"
    assert csv_cell("P0001") == "P0001"
    assert csv_cell(-5) == -5
    assert csv_cell(None) == ""


def test_header_leaves_first_then_rows_in_batches_that_equal_the_whole_file(db):
    for pid in ("a", "b", "c", "d", "e"):
        add_patient(db, pid)
    cohort = compile_cohort(CohortDefinition.model_validate(diabetes()))

    chunks = list(export_csv(db, cohort, batch_size=2))
    whole = "".join(export_csv(db, cohort, batch_size=1000))

    assert [chunk.count("\n") for chunk in chunks] == [1, 2, 2, 1]
    assert chunks[0].startswith("patient_id,")
    assert "".join(chunks) == whole


def test_no_empty_chunk_when_the_count_is_a_multiple_of_the_batch_size(db):
    for pid in ("a", "b", "c", "d"):
        add_patient(db, pid)
    cohort = compile_cohort(CohortDefinition.model_validate(diabetes()))

    chunks = list(export_csv(db, cohort, batch_size=2))

    assert [chunk.count("\n") for chunk in chunks] == [1, 2, 2]
