from datetime import date
from decimal import Decimal

import pytest

from app.importer.clean import Reason
from app.importer.pipeline import (
    Patient,
    clean_conditions,
    clean_lab_results,
    clean_medications,
)

AS_OF = date(2026, 11, 25)
ALIVE = Patient("P1", date(1970, 5, 1), "F", None)
DEAD = Patient("P2", date(1950, 1, 1), "M", date(2020, 3, 1))
PATIENTS = {"P1": ALIVE, "P2": DEAD}


def numbered(*raws):
    return list(enumerate(raws, start=2))


def reasons(rejected):
    return [(r.source_row, r.reason) for r in rejected]


def condition(patient="P1", code="E11.9", system="ICD10", start="2020-01-01", end=""):
    return {
        "patient_id": patient,
        "code": code,
        "code_system": system,
        "description": "Type 2 diabetes",
        "start_date": start,
        "end_date": end,
    }


def medication(patient="P1", drug="Metformin 500 mg", start="2020-01-01", end=""):
    return {"patient_id": patient, "drug_name": drug, "start_date": start, "end_date": end}


def lab(patient="P1", test="HbA1c", value="7.3", unit="%", day="2021-01-01"):
    return {
        "patient_id": patient,
        "test_name": test,
        "value": value,
        "unit": unit,
        "result_date": day,
    }


class TestConditions:
    def test_icd10_code_is_normalized_and_the_raw_code_is_kept(self):
        (cond,), _ = clean_conditions(numbered(condition(code="e119")), PATIENTS, AS_OF)
        assert (cond.code, cond.code_raw) == ("E11.9", "e119")

    def test_snomed_code_is_not_touched(self):
        (cond,), _ = clean_conditions(
            numbered(condition(code="44054006", system="SNOMED")), PATIENTS, AS_OF
        )
        assert cond.code == "44054006"

    def test_row_of_a_patient_who_was_not_accepted_is_rejected(self):
        accepted, rejected = clean_conditions(numbered(condition(patient="P9")), PATIENTS, AS_OF)
        assert accepted == []
        assert reasons(rejected) == [(2, Reason.PARENT_REJECTED)]

    def test_start_before_birth(self):
        _, rejected = clean_conditions(numbered(condition(start="1960-01-01")), PATIENTS, AS_OF)
        assert reasons(rejected) == [(2, Reason.BEFORE_BIRTH)]

    def test_start_after_death(self):
        _, rejected = clean_conditions(
            numbered(condition(patient="P2", start="2021-01-01")), PATIENTS, AS_OF
        )
        assert reasons(rejected) == [(2, Reason.AFTER_DEATH)]

    def test_future_start(self):
        _, rejected = clean_conditions(numbered(condition(start="2028-01-01")), PATIENTS, AS_OF)
        assert reasons(rejected) == [(2, Reason.FUTURE_DATE)]

    def test_end_before_start(self):
        _, rejected = clean_conditions(
            numbered(condition(start="2020-02-01", end="2020-01-01")), PATIENTS, AS_OF
        )
        assert reasons(rejected) == [(2, Reason.END_BEFORE_START)]

    def test_missing_start_date(self):
        _, rejected = clean_conditions(numbered(condition(start="")), PATIENTS, AS_OF)
        assert reasons(rejected) == [(2, Reason.MISSING_VALUE)]

    def test_unknown_code_system(self):
        _, rejected = clean_conditions(numbered(condition(system="ICD9")), PATIENTS, AS_OF)
        assert reasons(rejected) == [(2, Reason.INVALID_VALUE)]

    def test_spelling_variants_of_one_diagnosis_are_duplicates(self):
        accepted, rejected = clean_conditions(
            numbered(condition(code="E11.9"), condition(code="E119")), PATIENTS, AS_OF
        )
        assert len(accepted) == 1
        assert reasons(rejected) == [(3, Reason.DUPLICATE)]

    def test_same_diagnosis_with_a_different_end_date_is_kept_twice(self):
        accepted, rejected = clean_conditions(
            numbered(condition(end=""), condition(end="2021-01-01")), PATIENTS, AS_OF
        )
        assert len(accepted) == 2
        assert rejected == []

    def test_a_rejected_first_diagnosis_lets_the_next_row_become_the_first(self):
        accepted, _ = clean_conditions(
            numbered(condition(start="1960-01-01"), condition(start="2015-06-01")),
            PATIENTS,
            AS_OF,
        )
        assert min(c.start_date for c in accepted) == date(2015, 6, 1)


class TestMedications:
    def test_valid_row(self):
        (med,), rejected = clean_medications(numbered(medication()), PATIENTS, AS_OF)
        assert med.drug_name == "Metformin 500 mg"
        assert rejected == []

    def test_slash_dates_are_read_month_first(self):
        (med,), _ = clean_medications(numbered(medication(start="03/22/2022")), PATIENTS, AS_OF)
        assert med.start_date == date(2022, 3, 22)

    def test_rows_of_unknown_patient_and_bad_dates_are_rejected(self):
        _, rejected = clean_medications(
            numbered(
                medication(patient="P9"),
                medication(start="2020-02-01", end="2020-01-01"),
                medication(start="2029-01-01"),
            ),
            PATIENTS,
            AS_OF,
        )
        assert reasons(rejected) == [
            (2, Reason.PARENT_REJECTED),
            (3, Reason.END_BEFORE_START),
            (4, Reason.FUTURE_DATE),
        ]

    def test_exact_duplicate(self):
        accepted, rejected = clean_medications(
            numbered(medication(), medication()), PATIENTS, AS_OF
        )
        assert len(accepted) == 1
        assert reasons(rejected) == [(3, Reason.DUPLICATE)]


class TestLabResults:
    def test_hba1c_name_with_trailing_space_is_normalized_and_raw_name_kept(self):
        (res,), _ = clean_lab_results(numbered(lab(test="HBA1C ")), PATIENTS, AS_OF)
        assert (res.test_name, res.test_name_raw) == ("hba1c", "HBA1C ")

    def test_mmol_per_mol_is_converted_and_raw_value_kept(self):
        (res,), _ = clean_lab_results(numbered(lab(value="64", unit="mmol/mol")), PATIENTS, AS_OF)
        assert (res.value, res.unit, res.value_raw, res.unit_raw) == (
            Decimal("8.0"),
            "%",
            "64",
            "mmol/mol",
        )

    def test_less_than_percent_is_kept_with_its_qualifier(self):
        (res,), _ = clean_lab_results(numbered(lab(value="<5.0")), PATIENTS, AS_OF)
        assert (res.value, res.qualifier) == (Decimal("5.0"), "<")

    def test_pending_and_empty_results_and_inconsistent_unit_are_rejected(self):
        _, rejected = clean_lab_results(
            numbered(lab(value="pending"), lab(value=""), lab(value="<5.0", unit="mmol/mol")),
            PATIENTS,
            AS_OF,
        )
        assert reasons(rejected) == [
            (2, Reason.NO_RESULT),
            (3, Reason.NO_RESULT),
            (4, Reason.INCONSISTENT_UNIT),
        ]

    @pytest.mark.parametrize(
        "value, unit",
        [
            ("7.3", ""),  # no unit
            ("7.3", "mg/dL"),  # a unit HbA1c is never reported in
            ("53", "%"),  # a mmol/mol value labelled "%"
            ("2.0", "%"),  # below any real result
            ("200", "mmol/mol"),  # converts to 20.45 %
        ],
    )
    def test_hba1c_with_a_wrong_unit_or_impossible_value_is_rejected(self, value, unit):
        _, rejected = clean_lab_results(numbered(lab(value=value, unit=unit)), PATIENTS, AS_OF)
        assert reasons(rejected) == [(2, Reason.INCONSISTENT_UNIT)]

    def test_hba1c_range_edges_are_accepted(self):
        accepted, rejected = clean_lab_results(
            numbered(lab(value="3.0"), lab(value="20.0", day="2021-02-01")), PATIENTS, AS_OF
        )
        assert len(accepted) == 2
        assert rejected == []

    def test_result_after_death_is_rejected(self):
        _, rejected = clean_lab_results(
            numbered(lab(patient="P2", day="2021-01-01")), PATIENTS, AS_OF
        )
        assert reasons(rejected) == [(2, Reason.AFTER_DEATH)]

    def test_two_values_on_the_same_day_are_both_kept(self):
        accepted, rejected = clean_lab_results(
            numbered(lab(value="6.8"), lab(value="7.4")), PATIENTS, AS_OF
        )
        assert len(accepted) == 2
        assert rejected == []

    def test_same_result_under_two_test_names_is_a_duplicate(self):
        accepted, rejected = clean_lab_results(
            numbered(lab(test="HbA1c"), lab(test="Hemoglobin A1c")), PATIENTS, AS_OF
        )
        assert len(accepted) == 1
        assert reasons(rejected) == [(3, Reason.DUPLICATE)]

    def test_other_tests_pass_through_with_their_unit(self):
        (res,), _ = clean_lab_results(
            numbered(lab(test="Creatinine", value="0.9", unit="mg/dL")), PATIENTS, AS_OF
        )
        assert (res.test_name, res.value, res.unit) == ("creatinine", Decimal("0.9"), "mg/dL")
