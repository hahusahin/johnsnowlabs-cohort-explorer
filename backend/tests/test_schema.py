import psycopg
import pytest

from app.schema import apply_schema


@pytest.fixture
def schema(conn):
    apply_schema(conn)
    return conn


def test_apply_schema_twice_is_harmless(schema):
    apply_schema(schema)


def test_latest_lab_lookup_can_be_answered_from_the_index(schema):
    """The engine's per-patient lookup must match the index (columns and sort order).

    Sequential scans are switched off so the tiny test table does not hide a mismatch.
    """
    schema.execute("SET LOCAL enable_seqscan = off")
    plan = schema.execute(
        "EXPLAIN SELECT l.value FROM lab_results l"
        " WHERE l.patient_id = 'P1' AND l.test_name = 'hba1c'"
        " ORDER BY l.result_date DESC, l.value DESC LIMIT 1"
    ).fetchall()
    assert "Index Only Scan using lab_results_latest_idx" in "\n".join(row[0] for row in plan)


@pytest.mark.parametrize(
    ("table", "index"),
    [("conditions", "conditions_patient_idx"), ("medications", "medications_patient_idx")],
)
def test_patient_history_lookup_can_be_answered_from_the_index(schema, table, index):
    schema.execute("SET LOCAL enable_seqscan = off")
    plan = schema.execute(
        f"EXPLAIN SELECT * FROM {table} WHERE patient_id = 'P1' ORDER BY start_date, id"
    ).fetchall()
    assert index in "\n".join(row[0] for row in plan)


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
