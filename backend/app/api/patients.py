from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel

from app.api.deps import NO_NUL, get_conn
from app.patients import get_patient_history

router = APIRouter(prefix="/patients", tags=["patients"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]


class ConditionOut(BaseModel):
    code: str
    code_system: Literal["ICD10", "SNOMED"]
    description: str | None
    start_date: date
    end_date: date | None


class MedicationOut(BaseModel):
    drug_name: str
    ingredients: list[str]
    start_date: date
    end_date: date | None


class LabOut(BaseModel):
    test_name: str
    value: Decimal
    qualifier: Literal["<"] | None
    unit: str
    value_raw: str
    unit_raw: str
    result_date: date


class PatientHistory(BaseModel):
    patient_id: str
    sex: Literal["F", "M"]
    birth_date: date
    death_date: date | None
    conditions: list[ConditionOut]
    medications: list[MedicationOut]
    labs: list[LabOut]


@router.get("/{patient_id}", response_model=PatientHistory)
def patient_history(patient_id: Annotated[str, Path(max_length=100, pattern=NO_NUL)], conn: Conn):
    history = get_patient_history(conn, patient_id)
    if history is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    return history
