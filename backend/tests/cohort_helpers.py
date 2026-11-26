from datetime import date, timedelta

from psycopg import sql

from app.cohorts.builder import compile_cohort
from app.cohorts.definition import CohortDefinition

INDEX = date(2020, 1, 1)


def add_patient(
    db,
    pid,
    birth=date(1970, 1, 1),
    conditions=(("E11.9", "ICD10", INDEX),),
    meds=(("Metformin 500 mg", INDEX + timedelta(days=30)),),
    labs=(("8.0", date(2021, 1, 1), None),),
    lab_test="hba1c",
):
    """Defaults describe a patient who is in the diabetes cohort; tests change one thing."""
    db.execute(
        "INSERT INTO patients (patient_id, birth_date, sex) VALUES (%s, %s, 'F')", (pid, birth)
    )
    for code, system, start in conditions:
        db.execute(
            "INSERT INTO conditions (patient_id, code, code_raw, code_system, start_date)"
            " VALUES (%s, %s, %s, %s, %s)",
            (pid, code, code, system, start),
        )
    for name, start in meds:
        db.execute(
            "INSERT INTO medications (patient_id, drug_name, start_date) VALUES (%s, %s, %s)",
            (pid, name, start),
        )
    for value, day, qualifier in labs:
        db.execute(
            "INSERT INTO lab_results (patient_id, test_name, test_name_raw, value, qualifier,"
            " unit, value_raw, unit_raw, result_date)"
            " VALUES (%s, %s, %s, %s, %s, '%%', %s, '%%', %s)",
            (pid, lab_test, lab_test, value, qualifier, value, day),
        )


def members(db, definition) -> set[str]:
    compiled = compile_cohort(CohortDefinition.model_validate(definition))
    query = compiled.query(sql.SQL("SELECT patient_id FROM members"))
    return {row[0] for row in db.execute(query, compiled.params)}
