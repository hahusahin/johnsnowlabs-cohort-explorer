"""CSV export of a compiled cohort. Rows are streamed from the database and sent in batches, so
memory does not grow with the size of the cohort."""

import csv
import io
from collections.abc import Iterator
from typing import Any

import psycopg
from psycopg import sql

from app.cohorts.builder import CompiledCohort
from app.cohorts.listing import MEMBER_ROWS

COLUMNS = ("patient_id", "sex", "birth_date", "death_date", "index_date", "age_at_index")

_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def csv_cell(value: Any) -> Any:
    """Excel runs a text cell that starts with = + - @ as a formula; a leading quote stops that."""
    if value is None:
        return ""
    if isinstance(value, str) and value.startswith(_FORMULA_STARTS):
        return "'" + value
    return value


def export_csv(
    conn: psycopg.Connection, cohort: CompiledCohort, batch_size: int = 1000
) -> Iterator[str]:
    """Yield the CSV text in chunks: the header first, then `batch_size` rows at a time."""
    query = cohort.query(
        sql.SQL("SELECT * FROM ({rows}) AS found ORDER BY patient_id").format(
            rows=MEMBER_ROWS.format(search=sql.SQL(""))
        )
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)

    def drain() -> str:
        chunk = buffer.getvalue()
        buffer.seek(0)
        buffer.truncate()
        return chunk

    yield drain()
    with conn.cursor() as cur:
        for count, row in enumerate(cur.stream(query, cohort.params), start=1):
            writer.writerow(csv_cell(value) for value in row)
            if count % batch_size == 0:
                yield drain()
    if rest := drain():
        yield rest
