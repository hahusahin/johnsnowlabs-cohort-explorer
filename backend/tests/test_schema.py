import psycopg
import pytest

from app.schema import apply_schema


@pytest.fixture
def schema(conn):
    apply_schema(conn)
    return conn


def test_apply_schema_twice_is_harmless(schema):
    apply_schema(schema)


def test_death_before_birth_is_refused_by_the_database(schema):
    with pytest.raises(psycopg.errors.CheckViolation):
        schema.execute("INSERT INTO patients VALUES ('P1', '2000-01-01', 'F', '1999-01-01')")


def test_end_before_start_is_refused_by_the_database(schema):
    schema.execute("INSERT INTO patients VALUES ('P1', '1970-01-01', 'F', NULL)")
    with pytest.raises(psycopg.errors.CheckViolation):
        schema.execute(
            "INSERT INTO conditions (patient_id, code, code_raw, code_system, start_date, end_date)"
            " VALUES ('P1', 'E11.9', 'E119', 'ICD10', '2020-02-01', '2020-01-01')"
        )


def test_row_of_an_unknown_patient_is_refused(schema):
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        schema.execute(
            "INSERT INTO medications (patient_id, drug_name, start_date)"
            " VALUES ('NOPE', 'Metformin 500 mg', '2020-01-01')"
        )
