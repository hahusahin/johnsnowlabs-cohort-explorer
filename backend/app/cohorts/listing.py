"""The paged patient list of a compiled cohort: search, sort and paging all happen in SQL."""

from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from app.cohorts.allowlist import PATIENT_SORT_COLUMNS, SORT_DIRECTIONS
from app.cohorts.builder import CompiledCohort

MEMBER_ROWS = sql.SQL(
    "SELECT m.patient_id, p.sex, p.birth_date, p.death_date, m.index_date,\n"
    "       extract(year FROM age(m.index_date, p.birth_date))::int AS age_at_index\n"
    "FROM members m JOIN patients p ON p.patient_id = m.patient_id\n"
    "{search}"
)


@dataclass(frozen=True)
class PatientPage:
    total: int
    items: list[dict[str, Any]]


def list_patients(
    conn: psycopg.Connection,
    cohort: CompiledCohort,
    *,
    page: int,
    page_size: int,
    sort: str,
    order: str,
    search: str | None,
) -> PatientPage:
    """`sort` and `order` are looked up in the allowlist; `search` is a parameter, never text."""
    params = {**cohort.params, "limit": page_size, "offset": (page - 1) * page_size}
    where = sql.SQL("")
    if search:
        params["search"] = search
        where = sql.SQL("WHERE position(lower(%(search)s) IN lower(m.patient_id)) > 0\n")

    listing = MEMBER_ROWS.format(search=where)
    count = cohort.query(sql.SQL("SELECT count(*) FROM ({}) AS found").format(listing))
    page_sql = sql.SQL(
        "SELECT * FROM ({listing}) AS found ORDER BY {col} {dir}, patient_id"
        " LIMIT %(limit)s OFFSET %(offset)s"
    ).format(listing=listing, col=PATIENT_SORT_COLUMNS[sort], dir=SORT_DIRECTIONS[order])

    total = conn.execute(count, params).fetchone()[0]
    with conn.cursor(row_factory=dict_row) as cur:
        items = cur.execute(cohort.query(page_sql), params).fetchall()
    return PatientPage(total=total, items=items)
