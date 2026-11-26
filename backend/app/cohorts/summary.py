"""Count, counts by sex and counts by 10-year age band (age at the index date) of a cohort."""

from dataclasses import dataclass

import psycopg
from psycopg import sql

from app.cohorts.builder import CompiledCohort

SEXES = ("F", "M")

_GROUPED = sql.SQL(
    "SELECT p.sex,\n"
    "       (extract(year FROM age(m.index_date, p.birth_date))::int / 10) * 10 AS band_start,\n"
    "       count(*)\n"
    "FROM members m JOIN patients p ON p.patient_id = m.patient_id\n"
    "GROUP BY p.sex, band_start"
)


@dataclass(frozen=True)
class CohortSummary:
    total: int
    by_sex: dict[str, int]
    by_age_band: dict[str, int]


def summarize(conn: psycopg.Connection, cohort: CompiledCohort) -> CohortSummary:
    """One pass over the members; both breakdowns come from the same grouped rows."""
    rows = conn.execute(cohort.query(_GROUPED), cohort.params).fetchall()
    by_sex = dict.fromkeys(SEXES, 0)
    bands: dict[int, int] = {}
    for sex, band_start, count in rows:
        by_sex[sex] += count
        bands[band_start] = bands.get(band_start, 0) + count
    by_age_band = {f"{start}-{start + 9}": bands[start] for start in sorted(bands)}
    return CohortSummary(total=sum(by_sex.values()), by_sex=by_sex, by_age_band=by_age_band)
