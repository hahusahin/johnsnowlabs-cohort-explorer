from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import cohorts, patients
from app.config import settings
from app.db import connect
from app.schema import apply_schema


def validation_error_response(request: Request, exc: RequestValidationError) -> JSONResponse:
    """422 with only where/what/type. The default body echoes the rejected input, and an input
    like NaN cannot be written as JSON, which turned a validation error into a 500."""
    issues = [{k: e[k] for k in ("loc", "msg", "type")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": issues})


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create the tables if they are missing, so a fresh start answers with empty results
    instead of a 500 before the first import."""
    with connect() as conn:
        apply_schema(conn)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Patient Cohort Explorer", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.add_exception_handler(RequestValidationError, validation_error_response)
    app.include_router(cohorts.router)
    app.include_router(patients.router)
    return app


app = create_app()
