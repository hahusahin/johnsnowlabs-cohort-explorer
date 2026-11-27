"""Turn raw CSV rows into accepted rows plus rejects. No database here.

Every table follows the same steps: clean each row (a bad row becomes a reject), then split off
exact duplicates (built from normalized values). Child rows are checked against the accepted
patients only, so a rejected patient takes all their rows with them (PARENT_REJECTED).
"""

from collections.abc import Callable, Hashable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TypeVar

from app.importer.clean import (
    Reason,
    Reject,
    normalize_icd10,
    normalize_test_name,
    parse_date,
    parse_lab_value,
)
from app.importer.dedupe import split_duplicates
from app.importer.rules import check_event_dates, check_patient_dates

RawRow = tuple[int, dict[str, str]]
T = TypeVar("T")


@dataclass(frozen=True)
class RejectedRow:
    source_file: str
    source_row: int
    reason: Reason
    raw: dict[str, str]


@dataclass(frozen=True)
class Patient:
    patient_id: str
    birth_date: date
    sex: str
    death_date: date | None


@dataclass(frozen=True)
class Condition:
    patient_id: str
    code: str
    code_raw: str
    code_system: str
    description: str
    start_date: date
    end_date: date | None


@dataclass(frozen=True)
class Medication:
    patient_id: str
    drug_name: str
    start_date: date
    end_date: date | None


@dataclass(frozen=True)
class LabResult:
    patient_id: str
    test_name: str
    test_name_raw: str
    value: Decimal
    qualifier: str | None
    unit: str
    value_raw: str
    unit_raw: str
    result_date: date


def _clean_table(
    source_file: str,
    rows: Iterable[RawRow],
    clean_one: Callable[[dict[str, str]], T],
    key: Callable[[T], Hashable],
) -> tuple[list[T], list[RejectedRow]]:
    rejected: list[RejectedRow] = []
    valid: list[tuple[int, dict[str, str], T]] = []
    for source_row, raw in rows:
        try:
            if None in raw or None in raw.values():
                # DictReader fills a short row with None and files extra fields under a None key
                raise Reject(Reason.MALFORMED_ROW)
            valid.append((source_row, raw, clean_one(raw)))
        except Reject as reject:
            rejected.append(RejectedRow(source_file, source_row, reject.reason, raw))

    kept, duplicates = split_duplicates(valid, lambda item: key(item[2]))
    rejected.extend(
        RejectedRow(source_file, source_row, Reason.DUPLICATE, raw)
        for source_row, raw, _ in duplicates
    )
    rejected.sort(key=lambda r: r.source_row)
    return [item for _, _, item in kept], rejected


def _clean_patient(raw: dict[str, str]) -> Patient:
    patient_id = raw["patient_id"].strip()
    birth_date = parse_date(raw["birth_date"])
    death_date = parse_date(raw["death_date"])
    if not patient_id or birth_date is None:
        raise Reject(Reason.MISSING_VALUE)
    sex = raw["sex"].strip()
    if sex not in ("F", "M"):
        raise Reject(Reason.INVALID_VALUE)
    check_patient_dates(birth_date, death_date)
    return Patient(patient_id, birth_date, sex, death_date)


def clean_patients(rows: Iterable[RawRow]) -> tuple[list[Patient], list[RejectedRow]]:
    return _clean_table("patients.csv", rows, _clean_patient, lambda p: p.patient_id)


def _owner(raw: dict[str, str], patients: Mapping[str, Patient]) -> Patient:
    patient = patients.get(raw["patient_id"].strip())
    if patient is None:
        raise Reject(Reason.PARENT_REJECTED)
    return patient


def _event_dates(
    raw: dict[str, str], start_column: str, patient: Patient, as_of: date
) -> tuple[date, date | None]:
    start = parse_date(raw[start_column])
    end = parse_date(raw["end_date"]) if "end_date" in raw else None
    if start is None:
        raise Reject(Reason.MISSING_VALUE)
    check_event_dates(start, end, patient.birth_date, patient.death_date, as_of)
    return start, end


def clean_conditions(
    rows: Iterable[RawRow], patients: Mapping[str, Patient], as_of: date
) -> tuple[list[Condition], list[RejectedRow]]:
    def clean_one(raw: dict[str, str]) -> Condition:
        patient = _owner(raw, patients)
        system = raw["code_system"].strip()
        if system not in ("ICD10", "SNOMED"):
            raise Reject(Reason.INVALID_VALUE)
        code = raw["code"].strip()
        if not code:
            raise Reject(Reason.MISSING_VALUE)
        if system == "ICD10":
            code = normalize_icd10(code)
        start, end = _event_dates(raw, "start_date", patient, as_of)
        return Condition(
            patient.patient_id, code, raw["code"], system, raw["description"], start, end
        )

    return _clean_table(
        "conditions.csv",
        rows,
        clean_one,
        lambda c: (c.patient_id, c.code, c.code_system, c.start_date, c.end_date),
    )


def clean_medications(
    rows: Iterable[RawRow], patients: Mapping[str, Patient], as_of: date
) -> tuple[list[Medication], list[RejectedRow]]:
    def clean_one(raw: dict[str, str]) -> Medication:
        patient = _owner(raw, patients)
        if not raw["drug_name"].strip():
            raise Reject(Reason.MISSING_VALUE)
        start, end = _event_dates(raw, "start_date", patient, as_of)
        return Medication(patient.patient_id, raw["drug_name"], start, end)

    return _clean_table(
        "medications.csv",
        rows,
        clean_one,
        lambda m: (m.patient_id, m.drug_name.strip().lower(), m.start_date, m.end_date),
    )


def clean_lab_results(
    rows: Iterable[RawRow], patients: Mapping[str, Patient], as_of: date
) -> tuple[list[LabResult], list[RejectedRow]]:
    def clean_one(raw: dict[str, str]) -> LabResult:
        patient = _owner(raw, patients)
        test_name = normalize_test_name(raw["test_name"])
        if not test_name:
            raise Reject(Reason.MISSING_VALUE)
        value, qualifier, unit = parse_lab_value(test_name, raw["value"], raw["unit"])
        result_date, _ = _event_dates(raw, "result_date", patient, as_of)
        return LabResult(
            patient.patient_id,
            test_name,
            raw["test_name"],
            value,
            qualifier,
            unit,
            raw["value"],
            raw["unit"],
            result_date,
        )

    return _clean_table(
        "lab_results.csv",
        rows,
        clean_one,
        lambda r: (r.patient_id, r.test_name, r.value, r.qualifier, r.unit, r.result_date),
    )
