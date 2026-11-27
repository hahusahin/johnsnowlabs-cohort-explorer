from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    postgres_user: str = "cohort"
    postgres_password: str = "cohort"
    postgres_db: str = "cohort"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    cors_origins: list[str] = ["http://localhost:3000"]

    def dsn(self, dbname: str | None = None) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{dbname or self.postgres_db}"
        )


settings = Settings()
