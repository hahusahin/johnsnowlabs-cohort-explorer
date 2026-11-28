from datetime import date

from tests.cohort_helpers import add_patient


def test_unknown_patient_is_404(client):
    assert client.get("/patients/nobody").status_code == 404


def test_patient_without_events_has_empty_lists(client, db):
    add_patient(db, "bare", conditions=(), meds=(), labs=())

    body = client.get("/patients/bare").json()

    assert body == {
        "patient_id": "bare",
        "sex": "F",
        "birth_date": "1970-01-01",
        "death_date": None,
        "conditions": [],
        "medications": [],
        "labs": [],
    }


def test_each_list_is_in_date_order_whatever_the_insert_order(client, db):
    add_patient(
        db,
        "p",
        conditions=(
            ("E11.9", "ICD10", date(2022, 1, 1)),
            ("44054006", "SNOMED", date(2019, 5, 1)),
            ("I10", "ICD10", date(2020, 3, 1)),
        ),
        meds=(
            ("Lisinopril 10 mg", date(2021, 1, 1)),
            ("Metformin 500 mg", date(2019, 6, 1)),
        ),
        labs=(
            ("8.0", date(2022, 2, 1), None),
            ("7.1", date(2019, 7, 1), None),
            ("7.5", date(2020, 7, 1), None),
        ),
    )

    body = client.get("/patients/p").json()

    assert [c["start_date"] for c in body["conditions"]] == [
        "2019-05-01",
        "2020-03-01",
        "2022-01-01",
    ]
    assert [m["drug_name"] for m in body["medications"]] == ["Metformin 500 mg", "Lisinopril 10 mg"]
    assert [lab["result_date"] for lab in body["labs"]] == [
        "2019-07-01",
        "2020-07-01",
        "2022-02-01",
    ]


def test_same_day_rows_keep_a_stable_order(client, db):
    day = date(2020, 1, 1)
    add_patient(db, "p", conditions=(), meds=(), labs=(("7.0", day, None), ("9.0", day, None)))

    values = [lab["value"] for lab in client.get("/patients/p").json()["labs"]]

    assert values == ["7.0", "9.0"]


def test_drug_lists_its_ingredients(client, db):
    add_patient(
        db,
        "p",
        conditions=(),
        labs=(),
        meds=(
            ("Janumet 50/1000", date(2020, 1, 1)),
            ("Glucophage", date(2020, 2, 1)),
            ("Not in the mapping", date(2020, 3, 1)),
        ),
    )

    meds = client.get("/patients/p").json()["medications"]

    assert [m["ingredients"] for m in meds] == [["metformin", "sitagliptin"], ["metformin"], []]


def test_a_drug_with_two_ingredients_is_one_row(client, db):
    add_patient(db, "p", conditions=(), labs=(), meds=(("Janumet 50/1000", date(2020, 1, 1)),))

    assert len(client.get("/patients/p").json()["medications"]) == 1


def test_lab_keeps_qualifier_and_raw_values(client, db):
    add_patient(db, "p", conditions=(), meds=(), labs=(("5.0", date(2020, 1, 1), "<"),))

    lab = client.get("/patients/p").json()["labs"][0]

    assert lab["qualifier"] == "<"
    assert lab["value_raw"] == "5.0"
    assert lab["unit_raw"] == "%"


def test_only_this_patients_rows_are_returned(client, db):
    add_patient(db, "one")
    add_patient(db, "two")

    body = client.get("/patients/one").json()

    assert len(body["conditions"]) == len(body["medications"]) == len(body["labs"]) == 1


def test_death_date_is_returned(client, db):
    add_patient(db, "gone", conditions=(), meds=(), labs=())
    db.execute("UPDATE patients SET death_date = '2021-06-01' WHERE patient_id = 'gone'")

    assert client.get("/patients/gone").json()["death_date"] == "2021-06-01"


def test_hostile_id_is_just_an_unknown_patient(client):
    assert client.get("/patients/x'; DROP TABLE patients; --").status_code == 404


def test_nul_character_in_patient_id_is_422_not_a_server_error(client):
    assert client.get("/patients/%00").status_code == 422
