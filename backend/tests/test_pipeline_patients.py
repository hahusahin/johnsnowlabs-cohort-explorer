from datetime import date

from app.importer.clean import Reason
from app.importer.pipeline import Patient, clean_patients


def row(patient_id="P1", birth="1970-05-01", sex="F", death=""):
    return {"patient_id": patient_id, "birth_date": birth, "sex": sex, "death_date": death}


def run(*raws):
    return clean_patients(list(enumerate(raws, start=2)))


def reasons(rejected):
    return [(r.source_row, r.reason) for r in rejected]


def test_valid_patient_is_accepted_with_parsed_dates():
    patients, rejected = run(row(birth="05/01/1970", death="2020-03-01"))
    assert patients == [Patient("P1", date(1970, 5, 1), "F", date(2020, 3, 1))]
    assert rejected == []


def test_alive_patient_has_no_death_date():
    (patient,), _ = run(row())
    assert patient.death_date is None


def test_death_before_birth_rejects_the_patient_and_keeps_the_raw_row():
    raw = row(birth="2000-01-01", death="1999-01-01")
    patients, rejected = run(raw)
    assert patients == []
    assert reasons(rejected) == [(2, Reason.DEATH_BEFORE_BIRTH)]
    assert rejected[0].raw == raw
    assert rejected[0].source_file == "patients.csv"


def test_missing_birth_date_is_rejected():
    _, rejected = run(row(birth=""))
    assert reasons(rejected) == [(2, Reason.MISSING_VALUE)]


def test_missing_patient_id_is_rejected():
    _, rejected = run(row(patient_id=" "))
    assert reasons(rejected) == [(2, Reason.MISSING_VALUE)]


def test_unreadable_date_is_rejected():
    _, rejected = run(row(birth="31/31/2000"))
    assert reasons(rejected) == [(2, Reason.BAD_DATE)]


def test_unknown_sex_is_rejected_not_repaired():
    _, rejected = run(row(sex="X"))
    assert reasons(rejected) == [(2, Reason.INVALID_VALUE)]


def test_repeated_patient_id_keeps_the_first_row_and_rejects_the_rest():
    patients, rejected = run(row(sex="F"), row(sex="M"))
    assert [p.sex for p in patients] == ["F"]
    assert reasons(rejected) == [(3, Reason.DUPLICATE)]


def test_one_bad_row_does_not_stop_the_others():
    patients, rejected = run(row("P1"), row("P2", sex="X"), row("P3"))
    assert [p.patient_id for p in patients] == ["P1", "P3"]
    assert reasons(rejected) == [(3, Reason.INVALID_VALUE)]
