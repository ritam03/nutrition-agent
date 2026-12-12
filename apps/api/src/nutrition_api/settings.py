from pathlib import Path

from nutrition_fooddb.paths import FOODS_JSON
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables or a .env file. Secrets never live in code."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://nutrition:nutrition@localhost:15432/nutrition"
    redis_url: str = "redis://localhost:6379/0"
    gemini_api_key: str = ""
    cors_origins: list[str] = ["http://localhost:3000"]

    # Auth: Supabase issues the tokens. Production verifies them with the project's public
    # keys (JWKS at SUPABASE_URL); local dev and tests can use the HS256 JWT secret instead.
    supabase_url: str = ""
    supabase_jwt_secret: str = ""
    jwt_audience: str = "authenticated"

    foods_json: Path = FOODS_JSON
    # "Today" for the 7-day edit window and default log dates. Users are in India.
    timezone: str = "Asia/Kolkata"
    log_edit_window_days: int = 7


settings = Settings()
