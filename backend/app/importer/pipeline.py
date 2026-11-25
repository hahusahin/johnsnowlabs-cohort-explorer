"""Turn raw CSV rows into accepted rows plus rejects. No database here."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from app.importer.clean import Reason, Reject, parse_date
from app.importer.dedupe import split_duplicates
from app.importer.rules import check_patient_dates

RawRow = tuple[int, dict[str, str]]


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
    rejected: list[RejectedRow] = []
    valid: list[tuple[int, dict[str, str], Patient]] = []
    for source_row, raw in rows:
        try:
            valid.append((source_row, raw, _clean_patient(raw)))
        except Reject as reject:
            rejected.append(RejectedRow("patients.csv", source_row, reject.reason, raw))

    kept, duplicates = split_duplicates(valid, lambda item: item[2].patient_id)
    rejected.extend(
        RejectedRow("patients.csv", source_row, Reason.DUPLICATE, raw)
        for source_row, raw, _ in duplicates
    )
    rejected.sort(key=lambda r: r.source_row)
    return [patient for _, _, patient in kept], rejected
