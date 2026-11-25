"""Rules that compare dates of one row with the patient's life or with the calendar.

Same contract as clean.py: return nothing when the row is fine, raise Reject otherwise.
"""

from datetime import date

from app.importer.clean import Reason, Reject


def check_patient_dates(birth_date: date, death_date: date | None) -> None:
    if death_date is not None and death_date < birth_date:
        raise Reject(Reason.DEATH_BEFORE_BIRTH)


def check_event_dates(
    start: date,
    end: date | None,
    birth_date: date,
    death_date: date | None,
    as_of: date,
) -> None:
    """Check a condition, medication or lab row. Labs pass their result date as `start`.

    A row can break several rules; the first one in this order is the reason recorded.
    """
    if start > as_of:
        raise Reject(Reason.FUTURE_DATE)
    if start < birth_date:
        raise Reject(Reason.BEFORE_BIRTH)
    if death_date is not None and start > death_date:
        raise Reject(Reason.AFTER_DEATH)
    if end is not None and end < start:
        raise Reject(Reason.END_BEFORE_START)
