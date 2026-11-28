import typing
from datetime import date

import pytest

from app.api.cohorts import cohort_patients
from app.cohorts.allowlist import PATIENT_SORT_COLUMNS
from tests.cohort_helpers import add_patient
from tests.sample_cohorts import diabetes


@pytest.fixture
def cohort_id(client):
    return client.post("/cohorts", json=diabetes()).json()["id"]


def ids(response):
    return [row["patient_id"] for row in response.json()["items"]]


def test_unknown_cohort_is_404(client):
    assert client.get("/cohorts/999999/patients").status_code == 404


def test_cohort_without_members_gives_empty_page(client, cohort_id):
    body = client.get(f"/cohorts/{cohort_id}/patients").json()
    assert body["total"] == 0
    assert body["items"] == []


def test_only_members_are_listed_with_derived_columns(client, db, cohort_id):
    add_patient(db, "in", birth=date(1970, 6, 1))
    add_patient(db, "out", labs=(("6.0", date(2021, 1, 1), None),))

    body = client.get(f"/cohorts/{cohort_id}/patients").json()

    assert body["total"] == 1
    assert body["items"] == [
        {
            "patient_id": "in",
            "sex": "F",
            "birth_date": "1970-06-01",
            "death_date": None,
            "index_date": "2020-01-01",
            "age_at_index": 49,
        }
    ]


def test_paging_covers_everyone_once_and_total_ignores_the_page(client, db, cohort_id):
    for n in range(5):
        add_patient(db, f"p{n}")

    first = client.get(f"/cohorts/{cohort_id}/patients?page=1&page_size=2").json()
    last = client.get(f"/cohorts/{cohort_id}/patients?page=3&page_size=2").json()
    beyond = client.get(f"/cohorts/{cohort_id}/patients?page=4&page_size=2").json()

    assert [r["patient_id"] for r in first["items"]] == ["p0", "p1"]
    assert [r["patient_id"] for r in last["items"]] == ["p4"]
    assert first["total"] == last["total"] == beyond["total"] == 5
    assert beyond["items"] == []


@pytest.mark.parametrize("query", ["page=0", "page_size=0", "page_size=101", "page=x"])
def test_bad_paging_is_rejected(client, cohort_id, query):
    assert client.get(f"/cohorts/{cohort_id}/patients?{query}").status_code == 422


def test_sorting_by_column_and_direction_with_stable_ties(client, db, cohort_id):
    add_patient(db, "a", birth=date(1975, 1, 1))
    add_patient(db, "b", birth=date(1960, 1, 1))
    add_patient(db, "c", birth=date(1960, 1, 1))

    asc = client.get(f"/cohorts/{cohort_id}/patients?sort=birth_date&order=asc")
    desc = client.get(f"/cohorts/{cohort_id}/patients?sort=birth_date&order=desc")

    assert ids(asc) == ["b", "c", "a"]
    assert ids(desc) == ["a", "b", "c"]


def test_sorting_by_derived_age(client, db, cohort_id):
    add_patient(db, "old", birth=date(1957, 1, 1))
    add_patient(db, "young", birth=date(1975, 1, 1))

    response = client.get(f"/cohorts/{cohort_id}/patients?sort=age_at_index&order=desc")

    assert ids(response) == ["old", "young"]


@pytest.mark.parametrize(
    "query",
    ["sort=password", "sort=birth_date;DROP TABLE patients", "order=sideways", "sort="],
)
def test_sort_outside_the_allowlist_is_rejected(client, db, cohort_id, query):
    assert client.get(f"/cohorts/{cohort_id}/patients?{query}").status_code == 422
    assert db.execute("SELECT to_regclass('patients')").fetchone()[0] is not None


def test_search_is_case_insensitive_contains(client, db, cohort_id):
    for pid in ("PAT-001", "PAT-120", "XYZ-777"):
        add_patient(db, pid)

    body = client.get(f"/cohorts/{cohort_id}/patients?q=pat-").json()

    assert body["total"] == 2
    assert ids(client.get(f"/cohorts/{cohort_id}/patients?q=120")) == ["PAT-120"]


@pytest.mark.parametrize("hostile", ["%", "_", "' OR 1=1 --", "\\"])
def test_search_text_is_data_not_a_pattern(client, db, cohort_id, hostile):
    add_patient(db, "plain")
    add_patient(db, "has_under%score")

    body = client.get(f"/cohorts/{cohort_id}/patients", params={"q": hostile}).json()

    expected = [pid for pid in ("has_under%score", "plain") if hostile in pid]
    assert [r["patient_id"] for r in body["items"]] == expected


def test_search_and_paging_work_together(client, db, cohort_id):
    for n in range(4):
        add_patient(db, f"match{n}")
    add_patient(db, "other")

    body = client.get(f"/cohorts/{cohort_id}/patients?q=match&page=2&page_size=3").json()

    assert body["total"] == 4
    assert [r["patient_id"] for r in body["items"]] == ["match3"]


def test_sort_options_match_the_allowlist():
    sort_type = typing.get_type_hints(cohort_patients, include_extras=True)["sort"]
    assert set(typing.get_args(sort_type)) == set(PATIENT_SORT_COLUMNS)


def test_nul_character_in_search_is_422_not_a_server_error(client):
    cohort_id = client.post("/cohorts", json=diabetes()).json()["id"]

    assert client.get(f"/cohorts/{cohort_id}/patients?q=%00").status_code == 422
