from datetime import date, timedelta
from typing import get_args

import pytest
from cohort_helpers import INDEX, add_patient, members
from psycopg import sql
from sample_cohorts import diabetes

from app.cohorts.builder import CRITERION_COMPILERS, compile_cohort
from app.cohorts.definition import CohortDefinition, Criterion


def test_patient_meeting_every_rule_is_in_the_cohort(db):
    add_patient(db, "P1")
    assert members(db, diabetes()) == {"P1"}


@pytest.mark.parametrize("code", ["E10.9", "E13.9", "E16.2", "E1", "I10"])
def test_decoy_diabetes_codes_do_not_start_a_cohort_membership(db, code):
    add_patient(db, "P1", conditions=((code, "ICD10", INDEX),))
    assert members(db, diabetes()) == set()


@pytest.mark.parametrize(
    "code, system",
    [("E11", "ICD10"), ("E11.9", "ICD10"), ("E11.65", "ICD10"), ("44054006", "SNOMED")],
)
def test_e11_its_subcodes_and_the_snomed_code_all_count(db, code, system):
    add_patient(db, "P1", conditions=((code, system, INDEX),))
    assert members(db, diabetes()) == {"P1"}


def test_snomed_code_must_come_with_the_snomed_system(db):
    add_patient(db, "P1", conditions=(("44054006", "ICD10", INDEX),))
    assert members(db, diabetes()) == set()


@pytest.mark.parametrize(
    "birth, in_cohort",
    [
        (date(1980, 1, 2), False),  # one day short of 40
        (date(1980, 1, 1), True),  # turns 40 on the index date
        (date(1954, 1, 2), True),  # 65 until the day after the index date
        (date(1954, 1, 1), False),  # turned 66 on the index date
    ],
)
def test_age_bounds_are_inclusive(db, birth, in_cohort):
    add_patient(db, "P1", birth=birth)
    assert (members(db, diabetes()) == {"P1"}) is in_cohort


@pytest.mark.parametrize(
    "offset, in_cohort",
    [(-1, False), (0, True), (90, True), (91, False)],
)
def test_metformin_window_boundaries(db, offset, in_cohort):
    add_patient(db, "P1", meds=(("Metformin 500 mg", INDEX + timedelta(days=offset)),))
    assert (members(db, diabetes()) == {"P1"}) is in_cohort


@pytest.mark.parametrize(
    "drug, in_cohort",
    [
        ("Glucophage", True),
        ("Janumet 50/1000", True),
        ("Januvia 100 mg", False),
        ("Lisinopril 10 mg", False),
    ],
)
def test_drug_names_count_through_their_ingredients(db, drug, in_cohort):
    add_patient(db, "P1", meds=((drug, INDEX + timedelta(days=10)),))
    assert (members(db, diabetes()) == {"P1"}) is in_cohort


def test_any_metformin_start_inside_the_window_counts(db):
    meds = (
        ("Metformin 500 mg", INDEX - timedelta(days=200)),
        ("Metformin 500 mg", INDEX + timedelta(days=200)),
        ("Glucophage", INDEX + timedelta(days=45)),
    )
    add_patient(db, "P1", meds=meds)
    assert members(db, diabetes()) == {"P1"}


@pytest.mark.parametrize(
    "labs, in_cohort",
    [
        ((("7.0", date(2021, 1, 1), None),), False),  # strictly above 7.0
        ((("7.1", date(2021, 1, 1), None),), True),
        ((), False),  # no HbA1c at all
        ((("8.0", date(2020, 6, 1), None), ("6.5", date(2021, 6, 1), None)), False),  # latest wins
        ((("6.5", date(2020, 6, 1), None), ("8.0", date(2021, 6, 1), None)), True),
        ((("6.8", date(2021, 1, 1), None), ("7.4", date(2021, 1, 1), None)), True),  # same day: max
        ((("8.0", date(2020, 6, 1), None), ("5.0", date(2021, 6, 1), "<")), False),  # '<5.0' result
    ],
)
def test_most_recent_hba1c_decides(db, labs, in_cohort):
    add_patient(db, "P1", labs=labs)
    assert (members(db, diabetes()) == {"P1"}) is in_cohort


@pytest.mark.parametrize(
    "operator, value, stored, in_cohort",
    [
        (">", 7.0, "7.5", False),  # '<7.5': the true value may be 6.0, so unknown, not a member
        (">=", 7.0, "7.5", False),
        (">", 7.0, "5.0", False),
        ("<", 7.0, "5.0", True),  # '<5.0' is below 7.0 for sure
        ("<", 7.0, "7.0", True),  # '<7.0' is below 7.0 for sure
        ("<=", 7.0, "7.0", True),
        ("<", 7.0, "7.5", False),  # '<7.5' may be 7.2: unknown
        ("=", 5.0, "5.0", False),  # a bound is never an exact value
    ],
)
def test_qualified_result_is_only_a_bound(db, operator, value, stored, in_cohort):
    add_patient(db, "P1", labs=((stored, date(2021, 1, 1), "<"),))
    lab = {"type": "latest_lab", "test": "hba1c", "operator": operator, "value": value}
    definition = diabetes(criteria=[lab])
    assert (members(db, definition) == {"P1"}) is in_cohort


def test_index_date_is_the_first_diagnosis_not_any_diagnosis(db):
    conditions = (("E11.9", "ICD10", INDEX), ("E11.9", "ICD10", date(2022, 1, 1)))
    meds = (("Metformin 500 mg", date(2022, 1, 10)),)
    add_patient(db, "P1", conditions=conditions, meds=meds)
    assert members(db, diabetes()) == set()


def test_first_diagnosis_comes_from_both_code_systems(db):
    conditions = (("E11.9", "ICD10", date(2022, 1, 1)), ("44054006", "SNOMED", INDEX))
    add_patient(db, "P1", conditions=conditions)
    assert members(db, diabetes()) == {"P1"}


def test_age_is_measured_at_the_first_diagnosis_not_today(db):
    add_patient(
        db, "P1", birth=date(1970, 1, 1), conditions=(("E11.9", "ICD10", date(2040, 1, 1)),)
    )
    assert members(db, diabetes(criteria=[{"type": "age_at_index", "min": 70, "max": 70}])) == {
        "P1"
    }


def test_a_cohort_without_criteria_is_everyone_with_the_index_event(db):
    add_patient(db, "P1")
    add_patient(db, "P2", conditions=(("I10", "ICD10", INDEX),))
    assert members(db, diabetes(criteria=[])) == {"P1"}


def test_every_criterion_type_has_a_compiler():
    union = get_args(get_args(Criterion)[0])
    assert set(CRITERION_COMPILERS) == set(union)


def test_values_are_parameters_never_part_of_the_sql_text(db):
    hostile = "x'; DROP TABLE patients; --"
    definition = diabetes()
    definition["criteria"][1]["ingredient"] = hostile
    definition["index_event"]["codes"][1]["code"] = hostile
    compiled = compile_cohort(CohortDefinition.model_validate(definition))
    text = compiled.query(sql.SQL("SELECT 1")).as_string(db)
    assert "DROP" not in text
    assert hostile.lower() in [str(v) for v in compiled.params.values()]
    add_patient(db, "P1")
    assert members(db, definition) == set()
    assert db.execute("SELECT count(*) FROM patients").fetchone()[0] == 1
