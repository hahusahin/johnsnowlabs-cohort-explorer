"""A different disease, drug, lab test and window run through the same engine, no code change.

The engine files must also stay free of diabetes words (CLAUDE.md rule), checked by grep.
"""

import re
from datetime import timedelta
from pathlib import Path

import pytest
from cohort_helpers import INDEX, add_patient, members
from sample_cohorts import diabetes

import app.cohorts as cohorts_package

HYPERTENSION = {
    "name": "Hypertension + lisinopril + creatinine < 1.3",
    "index_event": {
        "source": "conditions",
        "codes": [{"system": "ICD10", "code": "I10"}],
        "pick": "first",
    },
    "criteria": [
        {"type": "age_at_index", "min": 30, "max": 80},
        {
            "type": "drug_start_after_index",
            "ingredient": "lisinopril",
            "min_days": 0,
            "max_days": 180,
        },
        {"type": "latest_lab", "test": "creatinine", "operator": "<", "value": 1.3},
    ],
}

STATIN_BEFORE = {
    "name": "Statin in the 30 days before the diagnosis, HbA1c at least 6.5",
    "index_event": HYPERTENSION["index_event"],
    "criteria": [
        {
            "type": "drug_start_after_index",
            "ingredient": "Atorvastatin",
            "min_days": -30,
            "max_days": 0,
        },
        {"type": "latest_lab", "test": "HbA1c", "operator": ">=", "value": 6.5},
    ],
}


def hypertensive(pid, db, **changes):
    defaults = {
        "conditions": (("I10", "ICD10", INDEX),),
        "meds": (("Lisinopril 10 mg", INDEX + timedelta(days=60)),),
        "labs": (("1.0", INDEX + timedelta(days=100), None),),
        "lab_test": "creatinine",
    }
    add_patient(db, pid, **{**defaults, **changes})


def test_hypertension_cohort_finds_its_patient(db):
    hypertensive("P1", db)
    assert members(db, HYPERTENSION) == {"P1"}


def test_diabetes_patients_are_not_in_the_hypertension_cohort(db):
    add_patient(db, "P1")
    assert members(db, HYPERTENSION) == set()


def test_the_same_database_answers_both_cohorts_independently(db):
    add_patient(db, "DIABETIC")
    hypertensive("HYPERTENSIVE", db)
    assert members(db, diabetes()) == {"DIABETIC"}
    assert members(db, HYPERTENSION) == {"HYPERTENSIVE"}


@pytest.mark.parametrize("days, in_cohort", [(180, True), (181, False)])
def test_a_longer_window_has_its_own_boundary(db, days, in_cohort):
    hypertensive("P1", db, meds=(("Lisinopril 10 mg", INDEX + timedelta(days=days)),))
    assert (members(db, HYPERTENSION) == {"P1"}) is in_cohort


@pytest.mark.parametrize("value, in_cohort", [("1.2", True), ("1.3", False), ("1.4", False)])
def test_less_than_is_strict(db, value, in_cohort):
    hypertensive("P1", db, labs=((value, INDEX + timedelta(days=100), None),))
    assert (members(db, HYPERTENSION) == {"P1"}) is in_cohort


def test_hba1c_is_not_confused_with_another_lab_test(db):
    hypertensive("P1", db, labs=(("9.0", INDEX, None),), lab_test="hba1c")
    assert members(db, HYPERTENSION) == set()


@pytest.mark.parametrize("offset, in_cohort", [(-31, False), (-30, True), (0, True), (1, False)])
def test_a_window_before_the_index_date_works_with_negative_days(db, offset, in_cohort):
    add_patient(
        db,
        "P1",
        conditions=(("I10", "ICD10", INDEX),),
        meds=(("Atorvastatin 20 mg", INDEX + timedelta(days=offset)),),
        labs=(("6.5", INDEX, None),),
    )
    assert (members(db, STATIN_BEFORE) == {"P1"}) is in_cohort


def test_engine_source_has_no_disease_drug_or_lab_names():
    words = re.compile(r"diabet|metformin|hba1c|\bE11\b|44054006", re.IGNORECASE)
    engine_files = [
        Path(cohorts_package.__file__).parent / n for n in ("builder.py", "allowlist.py")
    ]
    for path in engine_files:
        assert not words.search(path.read_text(encoding="utf-8")), path.name
