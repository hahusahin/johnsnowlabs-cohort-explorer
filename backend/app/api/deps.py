from collections.abc import Iterator

import psycopg

from app.db import connect


def get_conn() -> Iterator[psycopg.Connection]:
    """One connection per request. Autocommit: each endpoint runs one statement, which is atomic.

    Tests replace this dependency with the rolled-back test connection.
    """
    with connect(autocommit=True) as conn:
        yield conn
