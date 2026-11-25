import psycopg

from app.config import settings


def connect(dbname: str | None = None, **kwargs) -> psycopg.Connection:
    return psycopg.connect(settings.dsn(dbname), **kwargs)
