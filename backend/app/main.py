from fastapi import FastAPI

from app.api import cohorts, patients


def create_app() -> FastAPI:
    app = FastAPI(title="Patient Cohort Explorer")
    app.include_router(cohorts.router)
    app.include_router(patients.router)
    return app


app = create_app()
