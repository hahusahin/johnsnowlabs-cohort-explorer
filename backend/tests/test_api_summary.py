from datetime import date

import pytest

from tests.cohort_helpers import add_patient
from tests.sample_cohorts import diabetes


@pytest.fixture
def cohort_id(client):
    return client.post("/cohorts", json=diabetes()).json()["id"]


def summary(client, cohort_id):
    return client.get(f"/cohorts/{cohort_id}/summary").json()


def test_unknown_cohort_is_404(client):
    assert client.get("/cohorts/999999/summary").status_code == 404


def test_empty_cohort_has_zero_counts_for_both_sexes(client, cohort_id):
    assert summary(client, cohort_id) == {"total": 0, "by_sex": {"F": 0, "M": 0}, "by_age_band": {}}


def test_counts_by_sex_and_band(client, db, cohort_id):
    add_patient(db, "a", birth=date(1975, 6, 1))
    add_patient(db, "b", birth=date(1965, 6, 1))
    add_patient(db, "c", birth=date(1965, 6, 1))
    db.execute("UPDATE patients SET sex = 'M' WHERE patient_id = 'c'")

    assert summary(client, cohort_id) == {
        "total": 3,
        "by_sex": {"F": 2, "M": 1},
        "by_age_band": {"40-49": 1, "50-59": 2},
    }


def test_band_edges_use_age_at_the_index_date(client, db, cohort_id):
    # index date is 2020-01-01: born 1980-01-01 is exactly 40, born 1980-01-02 is still 39
    add_patient(db, "forty", birth=date(1980, 1, 1))
    add_patient(db, "fifty", birth=date(1970, 1, 1))
    add_patient(db, "fifty_nine", birth=date(1960, 1, 2))
    add_patient(db, "sixty_five", birth=date(1955, 1, 1))
    add_patient(db, "thirty_nine", birth=date(1980, 1, 2))

    assert summary(client, cohort_id)["by_age_band"] == {"40-49": 1, "50-59": 2, "60-69": 1}


def test_age_band_does_not_depend_on_today_or_death(client, db, cohort_id):
    add_patient(db, "gone", birth=date(1970, 1, 1))
    db.execute("UPDATE patients SET death_date = '2021-06-01' WHERE patient_id = 'gone'")

    body = summary(client, cohort_id)

    assert body["by_age_band"] == {"50-59": 1}


def test_non_members_are_not_counted(client, db, cohort_id):
    add_patient(db, "in")
    add_patient(db, "low_hba1c", labs=(("6.5", date(2021, 1, 1), None),))
    add_patient(db, "no_diabetes", conditions=(("E10.9", "ICD10", date(2020, 1, 1)),))

    assert summary(client, cohort_id)["total"] == 1


def test_summary_agrees_with_the_patient_list(client, db, cohort_id):
    for n in range(7):
        add_patient(db, f"p{n}", birth=date(1960 + n * 3, 1, 1))

    listed = client.get(f"/cohorts/{cohort_id}/patients").json()["total"]
    body = summary(client, cohort_id)

    assert (
        body["total"] == listed == sum(body["by_sex"].values()) == sum(body["by_age_band"].values())
    )
