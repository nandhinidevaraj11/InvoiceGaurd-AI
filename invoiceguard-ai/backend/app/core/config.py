from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = ""
    supabase_url: str = ""
    supabase_secret_key: str = ""
    supabase_bucket: str = "invoices"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    allowed_clerk_emails: str = ""  # comma separated; empty means nobody
    cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = 10

    @property
    def clerks(self) -> set[str]:
        return {e.strip().lower() for e in self.allowed_clerk_emails.split(",") if e.strip()}

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
