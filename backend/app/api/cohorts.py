from datetime import date, datetime
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Path, Query
from fastapi.responses import StreamingResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app.api.deps import BIGINT_MAX, NO_NUL, get_conn
from app.cohorts.builder import CompiledCohort, compile_cohort
from app.cohorts.definition import CohortDefinition
from app.cohorts.export import export_csv
from app.cohorts.listing import list_patients
from app.cohorts.summary import summarize

router = APIRouter(prefix="/cohorts", tags=["cohorts"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]


class SavedCohort(BaseModel):
    id: int
    name: str
    definition: CohortDefinition
    created_at: datetime


@router.post("", status_code=201, response_model=SavedCohort)
def create_cohort(definition: CohortDefinition, conn: Conn):
    """Invalid definitions never reach this body: FastAPI answers 422 with the pydantic errors."""
    row = conn.execute(
        "INSERT INTO cohorts (name, definition) VALUES (%s, %s) RETURNING id, name, created_at",
        (definition.name, Jsonb(definition.model_dump(mode="json"))),
    ).fetchone()
    return SavedCohort(id=row[0], name=row[1], definition=definition, created_at=row[2])


def load_cohort(cohort_id: Annotated[int, Path(ge=1, le=BIGINT_MAX)], conn: Conn) -> CompiledCohort:
    row = conn.execute("SELECT definition FROM cohorts WHERE id = %s", (cohort_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Cohort not found")
    return compile_cohort(CohortDefinition.model_validate(row[0]))


class PatientRow(BaseModel):
    patient_id: str
    sex: Literal["F", "M"]
    birth_date: date
    death_date: date | None
    index_date: date
    age_at_index: int


class PatientList(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[PatientRow]


@router.get("/{cohort_id}/patients", response_model=PatientList)
def cohort_patients(
    cohort: Annotated[CompiledCohort, Depends(load_cohort)],
    conn: Conn,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    sort: Literal["patient_id", "sex", "birth_date", "index_date", "age_at_index"] = "patient_id",
    order: Literal["asc", "desc"] = "asc",
    q: Annotated[str | None, Query(max_length=100, pattern=NO_NUL)] = None,
):
    result = list_patients(
        conn, cohort, page=page, page_size=page_size, sort=sort, order=order, search=q
    )
    return PatientList(total=result.total, page=page, page_size=page_size, items=result.items)


class CohortSummaryResponse(BaseModel):
    total: int
    by_sex: dict[str, int]
    by_age_band: dict[str, int]


@router.get("/{cohort_id}/summary", response_model=CohortSummaryResponse)
def cohort_summary(cohort: Annotated[CompiledCohort, Depends(load_cohort)], conn: Conn):
    result = summarize(conn, cohort)
    return CohortSummaryResponse(
        total=result.total, by_sex=result.by_sex, by_age_band=result.by_age_band
    )


@router.get("/{cohort_id}/export")
def cohort_export(
    cohort_id: Annotated[int, Path(ge=1, le=BIGINT_MAX)],
    cohort: Annotated[CompiledCohort, Depends(load_cohort)],
    conn: Conn,
):
    """The whole cohort as a CSV file. An unknown cohort is a 404 before any byte is sent."""
    return StreamingResponse(
        export_csv(conn, cohort),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="cohort-{cohort_id}.csv"'},
    )
