from collections.abc import Iterator

import psycopg

from app.db import connect

NO_NUL = r"^[^\x00]*$"
"""PostgreSQL text cannot hold a NUL character; it would come back as a 500."""

BIGINT_MAX = 2**63 - 1


def get_conn() -> Iterator[psycopg.Connection]:
    """One connection per request. Autocommit: each endpoint runs one statement, which is atomic.

    Tests replace this dependency with the rolled-back test connection.
    """
    with connect(autocommit=True) as conn:
        yield conn
