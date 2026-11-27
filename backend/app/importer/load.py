"""Read the four CSV files, clean them, and rebuild the clean tables.

Everything runs on the connection's current transaction and nothing is committed here: the caller
commits (CLI) or rolls back (tests). If anything fails, the old data is still there.
Saved cohorts (`cohorts`) are not touched.
"""

import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field, fields
from datetime import date
from pathlib import Path

import psycopg
from psycopg import sql

from app.importer.drugs import drug_ingredient_rows
from app.importer.pipeline import (
    Condition,
    LabResult,
    Medication,
    Patient,
    RejectedRow,
    clean_conditions,
    clean_lab_results,
    clean_medications,
    clean_patients,
)
from app.importer.reader import read_csv
from app.schema import apply_schema

CLEAN_TABLES = (
    "import_rejects",
    "lab_results",
    "medications",
    "conditions",
    "drug_ingredients",
    "patients",
)


@dataclass
class TableReport:
    read: int
    accepted: int
    rejected: Counter[str]


@dataclass
class ImportReport:
    tables: dict[str, TableReport] = field(default_factory=dict)
    unmapped_drugs: list[str] = field(default_factory=list)


def _copy(conn: psycopg.Connection, table: str, columns: list[str], rows: Iterable) -> None:
    query = sql.SQL("COPY {} ({}) FROM STDIN").format(
        sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns))
    )
    with conn.cursor().copy(query) as copy:
        for row in rows:
            copy.write_row(row)


def _copy_dataclasses(conn: psycopg.Connection, table: str, cls: type, items: list) -> None:
    """Column names are the dataclass field names, in field order."""
    columns = [f.name for f in fields(cls)]
    _copy(conn, table, columns, (tuple(getattr(i, c) for c in columns) for i in items))


def _report(read: int, accepted: int, rejected: list[RejectedRow]) -> TableReport:
    if read != accepted + len(rejected):
        raise RuntimeError(f"rows lost: read {read}, accepted {accepted}, rejected {len(rejected)}")
    return TableReport(read, accepted, Counter(r.reason.value for r in rejected))


def load_all(conn: psycopg.Connection, data_dir: Path, as_of: date) -> ImportReport:
    apply_schema(conn)

    patient_rows = list(read_csv(data_dir / "patients.csv"))
    patients, rejects = clean_patients(patient_rows)
    by_id = {p.patient_id: p for p in patients}
    report = ImportReport()
    report.tables["patients"] = _report(len(patient_rows), len(patients), rejects)
    all_rejects = list(rejects)

    cleaned: dict[str, tuple[type, list]] = {"patients": (Patient, patients)}
    for name, cls, clean in (
        ("conditions", Condition, clean_conditions),
        ("medications", Medication, clean_medications),
        ("lab_results", LabResult, clean_lab_results),
    ):
        rows = list(read_csv(data_dir / f"{name}.csv"))
        accepted, rejected = clean(rows, by_id, as_of)
        report.tables[name] = _report(len(rows), len(accepted), rejected)
        cleaned[name] = (cls, accepted)
        all_rejects.extend(rejected)

    medications = cleaned["medications"][1]
    ingredient_rows, report.unmapped_drugs = drug_ingredient_rows(m.drug_name for m in medications)

    conn.execute(
        sql.SQL("TRUNCATE {} RESTART IDENTITY").format(
            sql.SQL(", ").join(map(sql.Identifier, CLEAN_TABLES))
        )
    )
    for table in ("patients", "conditions", "medications", "lab_results"):
        cls, items = cleaned[table]
        _copy_dataclasses(conn, table, cls, items)
    _copy(conn, "drug_ingredients", ["drug_name", "ingredient"], ingredient_rows)
    _copy(
        conn,
        "import_rejects",
        ["source_file", "source_row", "reason_code", "raw"],
        ((r.source_file, r.source_row, r.reason.value, json.dumps(r.raw)) for r in all_rejects),
    )
    # Fresh statistics for the planner; autovacuum would only get to it up to a minute later.
    conn.execute(
        sql.SQL("ANALYZE {}").format(sql.SQL(", ").join(map(sql.Identifier, CLEAN_TABLES)))
    )
    return report
