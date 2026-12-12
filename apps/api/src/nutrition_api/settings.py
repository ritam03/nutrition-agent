from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables or a .env file. Secrets never live in code."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://nutrition:nutrition@localhost:5432/nutrition"
    redis_url: str = "redis://localhost:6379/0"
    gemini_api_key: str = ""
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
