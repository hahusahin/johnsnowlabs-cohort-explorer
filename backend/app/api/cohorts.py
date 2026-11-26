from datetime import datetime
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app.api.deps import get_conn
from app.cohorts.definition import CohortDefinition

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
