from fastapi import FastAPI

from app.api import cohorts


def create_app() -> FastAPI:
    app = FastAPI(title="Patient Cohort Explorer")
    app.include_router(cohorts.router)
    return app


app = create_app()
