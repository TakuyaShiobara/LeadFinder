from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    MOCK_MODE: bool = True

    GOOGLE_PLACES_API_KEY: str = ""

    GOOGLE_OAUTH_CLIENT_ID: str = ""
    GOOGLE_OAUTH_CLIENT_SECRET: str = ""
    GOOGLE_OAUTH_REDIRECT_URI: str = "http://localhost:8000/api/auth/callback"

    HOST: str = "0.0.0.0"
    PORT: int = 8000

    DATABASE_PATH: str = "./data/leadfinder.db"
    TOKEN_STORE_PATH: str = "./.secrets/token.json"
    MOCK_SHEET_STORE_PATH: str = "./data/mock_sheet_store.json"

    MAX_RESULTS_PER_REQUEST: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
