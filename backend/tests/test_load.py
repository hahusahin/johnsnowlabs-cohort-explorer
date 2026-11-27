import csv
from datetime import date

import pytest

from app.importer.load import load_all

AS_OF = date(2026, 11, 25)

FILES = {
    "patients.csv": (
        ["patient_id", "birth_date", "sex", "death_date"],
        [
            ["P1", "1970-05-01", "F", ""],
            ["P2", "2000-01-01", "M", "1999-01-01"],
            ["P3", "1960-01-01", "M", "2020-03-01"],
        ],
    ),
    "conditions.csv": (
        ["patient_id", "code", "code_system", "description", "start_date", "end_date"],
        [
            ["P1", "E119", "ICD10", "Type 2 diabetes", "03/22/2020", ""],
            ["P1", "E11.9", "ICD10", "Type 2 diabetes", "2020-03-22", ""],
            ["P2", "E11.9", "ICD10", "Type 2 diabetes", "2010-01-01", ""],
            ["P3", "I10", "ICD10", 'He said "ok" \\ back, then left', "2021-01-01", ""],
        ],
    ),
    "medications.csv": (
        ["patient_id", "drug_name", "start_date", "end_date"],
        [
            ["P1", "Janumet 50/1000", "2020-04-01", ""],
            ["P1", "Mystery drug 5 mg", "2020-04-01", ""],
        ],
    ),
    "lab_results.csv": (
        ["patient_id", "test_name", "value", "unit", "result_date"],
        [
            ["P1", "HBA1C ", "7.4", "%", "2021-01-01"],
            ["P1", "HbA1c", "pending", "%", "2021-02-01"],
            ["P1", "HbA1c", "64", "mmol/mol", "2021-03-01"],
        ],
    ),
}

TABLES = [
    "patients",
    "conditions",
    "medications",
    "drug_ingredients",
    "lab_results",
    "import_rejects",
]


@pytest.fixture
def data_dir(tmp_path):
    for name, (header, rows) in FILES.items():
        with open(tmp_path / name, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\r\n")
            writer.writerow(header)
            writer.writerows(rows)
    return tmp_path


def snapshot(conn):
    return {t: conn.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall() for t in TABLES}


def test_report_counts_read_accepted_and_rejected_per_table(conn, data_dir):
    report = load_all(conn, data_dir, AS_OF)
    patients = report.tables["patients"]
    conditions = report.tables["conditions"]
    assert (patients.read, patients.accepted) == (3, 2)
    assert dict(patients.rejected) == {"DEATH_BEFORE_BIRTH": 1}
    assert (conditions.read, conditions.accepted) == (4, 1)
    assert dict(conditions.rejected) == {"DUPLICATE": 1, "PARENT_REJECTED": 1, "AFTER_DEATH": 1}
    assert dict(report.tables["lab_results"].rejected) == {"NO_RESULT": 1}


def test_clean_tables_hold_normalized_values_and_raw_values(conn, data_dir):
    load_all(conn, data_dir, AS_OF)
    code, code_raw, start = conn.execute(
        "SELECT code, code_raw, start_date FROM conditions"
    ).fetchone()
    assert (code, code_raw, start) == ("E11.9", "E119", date(2020, 3, 22))
    labs = conn.execute(
        "SELECT test_name, test_name_raw, value, unit, value_raw, unit_raw"
        " FROM lab_results ORDER BY result_date"
    ).fetchall()
    assert [tuple(map(str, row)) for row in labs] == [
        ("hba1c", "HBA1C ", "7.4", "%", "7.4", "%"),
        ("hba1c", "HbA1c", "8.0", "%", "64", "mmol/mol"),
    ]


def test_rejects_keep_file_line_reason_and_the_untouched_raw_row(conn, data_dir):
    load_all(conn, data_dir, AS_OF)
    rows = conn.execute(
        "SELECT source_file, source_row, reason_code, raw FROM import_rejects"
        " WHERE reason_code = 'AFTER_DEATH'"
    ).fetchall()
    assert rows == [
        (
            "conditions.csv",
            5,
            "AFTER_DEATH",
            {
                "patient_id": "P3",
                "code": "I10",
                "code_system": "ICD10",
                "description": 'He said "ok" \\ back, then left',
                "start_date": "2021-01-01",
                "end_date": "",
            },
        )
    ]
    assert conn.execute("SELECT count(*) FROM import_rejects").fetchone()[0] == 5


def test_drug_ingredients_come_from_the_accepted_medications(conn, data_dir):
    report = load_all(conn, data_dir, AS_OF)
    rows = conn.execute("SELECT * FROM drug_ingredients ORDER BY ingredient").fetchall()
    assert rows == [("Janumet 50/1000", "metformin"), ("Janumet 50/1000", "sitagliptin")]
    assert report.unmapped_drugs == ["Mystery drug 5 mg"]
    assert conn.execute("SELECT count(*) FROM medications").fetchone()[0] == 2


def test_running_the_import_twice_gives_the_same_database(conn, data_dir):
    load_all(conn, data_dir, AS_OF)
    first = snapshot(conn)
    load_all(conn, data_dir, AS_OF)
    assert snapshot(conn) == first


def test_import_replaces_old_rows_and_keeps_saved_cohorts(conn, data_dir):
    load_all(conn, data_dir, AS_OF)
    conn.execute("INSERT INTO cohorts (name, definition) VALUES ('keep me', '{}')")
    conn.execute("INSERT INTO patients VALUES ('OLD', '1990-01-01', 'F', NULL)")
    load_all(conn, data_dir, AS_OF)
    assert conn.execute("SELECT count(*) FROM patients WHERE patient_id = 'OLD'").fetchone()[0] == 0
    assert conn.execute("SELECT name FROM cohorts").fetchall() == [("keep me",)]


def test_a_truncated_or_overlong_line_is_rejected_and_the_rest_still_loads(conn, data_dir):
    with open(data_dir / "patients.csv", "a", newline="", encoding="utf-8") as handle:
        handle.write("P4,1980-01-01,F\r\n")  # death_date column missing
        handle.write("P5,1980-01-01,F,,extra\r\n")  # one field too many
        handle.write("P6,1981-01-01,M,\r\n")
    report = load_all(conn, data_dir, AS_OF)
    assert dict(report.tables["patients"].rejected) == {"DEATH_BEFORE_BIRTH": 1, "MALFORMED_ROW": 2}
    ids = conn.execute("SELECT patient_id FROM patients ORDER BY 1").fetchall()
    assert ids == [("P1",), ("P3",), ("P6",)]
    rows = conn.execute(
        "SELECT source_row FROM import_rejects WHERE reason_code = 'MALFORMED_ROW' ORDER BY 1"
    ).fetchall()
    assert rows == [(5,), (6,)]
