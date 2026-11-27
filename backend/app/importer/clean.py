"""Row-level cleaning rules. Pure functions: no database, no files.

A function either returns a cleaned value or raises Reject with a reason code.
Nothing is guessed: when the right value cannot be known, the row is rejected.
"""

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import StrEnum


class Reason(StrEnum):
    """Every reject reason code in one place; a typo becomes an AttributeError, not a new code."""

    BAD_DATE = "BAD_DATE"
    MISSING_VALUE = "MISSING_VALUE"
    INVALID_VALUE = "INVALID_VALUE"
    MALFORMED_ROW = "MALFORMED_ROW"
    NO_RESULT = "NO_RESULT"
    INCONSISTENT_UNIT = "INCONSISTENT_UNIT"
    DEATH_BEFORE_BIRTH = "DEATH_BEFORE_BIRTH"
    PARENT_REJECTED = "PARENT_REJECTED"
    AFTER_DEATH = "AFTER_DEATH"
    BEFORE_BIRTH = "BEFORE_BIRTH"
    END_BEFORE_START = "END_BEFORE_START"
    FUTURE_DATE = "FUTURE_DATE"
    DUPLICATE = "DUPLICATE"


class Reject(Exception):
    def __init__(self, reason: Reason):
        super().__init__(reason)
        self.reason = reason


def parse_date(raw: str) -> date | None:
    """Parse YYYY-MM-DD or MM/DD/YYYY. Empty text means no date."""
    text = raw.strip()
    if not text:
        return None
    fmt = "%m/%d/%Y" if "/" in text else "%Y-%m-%d"
    try:
        return datetime.strptime(text, fmt).date()
    except ValueError:
        raise Reject(Reason.BAD_DATE) from None


def normalize_icd10(raw: str) -> str:
    """E119, e11.9 and E11.9 are the same code: upper case, dot after the 3rd character."""
    code = raw.strip().upper()
    if "." not in code and len(code) > 3:
        code = f"{code[:3]}.{code[3:]}"
    return code


# Every spelling seen in the sources -> the standard name. A test missing here keeps its own
# (trimmed, lower case) name, so adding a synonym is a data change, not a code change.
TEST_NAME_SYNONYMS = {
    "hba1c": "hba1c",
    "hemoglobin a1c": "hba1c",
    "glycated haemoglobin": "hba1c",
}


def normalize_test_name(raw: str) -> str:
    name = raw.strip().lower()
    return TEST_NAME_SYNONYMS.get(name, name)


HBA1C_UNITS = {"%", "mmol/mol"}
HBA1C_PERCENT_RANGE = (Decimal("3.0"), Decimal("20.0"))

_NUMBER = re.compile(r"\d+(\.\d+)?")


def parse_lab_value(
    test_name: str, raw_value: str, raw_unit: str
) -> tuple[Decimal, str | None, str]:
    """Return (value, qualifier, unit). HbA1c in mmol/mol is converted to %."""
    text = raw_value.strip()
    qualifier = None
    if text.startswith("<"):
        qualifier, text = "<", text[1:]
    if not _NUMBER.fullmatch(text):
        raise Reject(Reason.NO_RESULT)
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise Reject(Reason.NO_RESULT) from None

    unit = raw_unit.strip()
    if test_name == "hba1c" and unit not in HBA1C_UNITS:
        raise Reject(Reason.INCONSISTENT_UNIT)
    if test_name == "hba1c" and unit == "mmol/mol":
        if qualifier:
            # the lowest real mmol/mol value is about 31, so "<5.0" cannot be in this unit
            raise Reject(Reason.INCONSISTENT_UNIT)
        # IFCC to NGSP; rounded to the 1 decimal that % results are reported with
        value = (value * Decimal("0.0915") + Decimal("2.15")).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
        unit = "%"
    if test_name == "hba1c" and not HBA1C_PERCENT_RANGE[0] <= value <= HBA1C_PERCENT_RANGE[1]:
        # e.g. 53 labelled "%": a mmol/mol value with the wrong unit, which cannot be known
        raise Reject(Reason.INCONSISTENT_UNIT)
    return value, qualifier, unit
