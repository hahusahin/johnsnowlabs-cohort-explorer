import pytest
from psycopg import sql

from app.config import settings
from app.db import connect

TEST_DB = f"{settings.postgres_db}_test"


@pytest.fixture(scope="session")
def test_db_name() -> str:
    """Create the test database once per session; tests never touch the dev database."""
    with connect("postgres", autocommit=True) as admin:
        exists = admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)
        ).fetchone()
        if not exists:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(TEST_DB)))
    return TEST_DB


@pytest.fixture
def conn(test_db_name: str):
    """A connection whose work is rolled back at the end of each test."""
    with connect(test_db_name) as connection:
        yield connection
        connection.rollback()
