import pytest
from psycopg import sql

from app.config import settings
from app.db import connect
from app.schema import apply_schema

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


@pytest.fixture
def db(conn):
    apply_schema(conn)
    conn.execute("TRUNCATE lab_results, medications, drug_ingredients, conditions, patients")
    conn.execute(
        "INSERT INTO drug_ingredients VALUES ('Metformin 500 mg', 'metformin'),"
        " ('Glucophage', 'metformin'), ('Janumet 50/1000', 'sitagliptin'),"
        " ('Janumet 50/1000', 'metformin'), ('Januvia 100 mg', 'sitagliptin'),"
        " ('Lisinopril 10 mg', 'lisinopril'), ('Atorvastatin 20 mg', 'atorvastatin')"
    )
    return conn


@pytest.fixture
def client(db):
    """API client whose requests use the rolled-back test connection."""
    from fastapi.testclient import TestClient

    from app.api.deps import get_conn
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[get_conn] = lambda: db
    return TestClient(app)
