"""One patient with their accepted diagnoses, drugs and labs, each list in date order."""

from typing import Any

import psycopg
from psycopg.rows import dict_row

_PATIENT = "SELECT patient_id, sex, birth_date, death_date FROM patients WHERE patient_id = %s"

_CONDITIONS = (
    "SELECT code, code_system, description, start_date, end_date FROM conditions"
    " WHERE patient_id = %s ORDER BY start_date, id"
)

_MEDICATIONS = (
    "SELECT m.drug_name, m.start_date, m.end_date,"
    "       coalesce(array_agg(di.ingredient ORDER BY di.ingredient)"
    "                FILTER (WHERE di.ingredient IS NOT NULL), '{}') AS ingredients"
    " FROM medications m LEFT JOIN drug_ingredients di ON di.drug_name = m.drug_name"
    " WHERE m.patient_id = %s GROUP BY m.id ORDER BY m.start_date, m.id"
)

_LABS = (
    "SELECT test_name, value, qualifier, unit, value_raw, unit_raw, result_date FROM lab_results"
    " WHERE patient_id = %s ORDER BY result_date, id"
)


def get_patient_history(conn: psycopg.Connection, patient_id: str) -> dict[str, Any] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        patient = cur.execute(_PATIENT, (patient_id,)).fetchone()
        if patient is None:
            return None
        return {
            **patient,
            "conditions": cur.execute(_CONDITIONS, (patient_id,)).fetchall(),
            "medications": cur.execute(_MEDICATIONS, (patient_id,)).fetchall(),
            "labs": cur.execute(_LABS, (patient_id,)).fetchall(),
        }
