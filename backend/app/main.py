from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import cohorts, patients
from app.config import settings


def create_app() -> FastAPI:
    app = FastAPI(title="Patient Cohort Explorer")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.include_router(cohorts.router)
    app.include_router(patients.router)
    return app


app = create_app()
