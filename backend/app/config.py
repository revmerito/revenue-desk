from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="RD_", extra="ignore")

    # SQLite for a laptop; production uses postgresql+psycopg://user:pass@host/db
    database_url: str = "sqlite:///./revenue_desk.db"
    # Creates missing tables on start (dev). With Postgres, run `alembic upgrade head` and set this to false.
    auto_create_tables: bool = True
    jwt_secret: str = "dev-only-secret-change-me-in-production-0123456789"
    jwt_expire_minutes: int = 60 * 12
    # Key for channel-manager credentials at rest (Fernet). Derived from jwt_secret when empty.
    secret_key: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Internal tool: the first admin is created with `python -m app.cli create-admin`.
    allow_signup: bool = False

    # STAAH Max web app (internal endpoints, pasted session token: tests only)
    staah_web_base: str = "https://max-api.staah.net/api"
    # STAAH Third Party Partner API: fill in when STAAH enables it (URLs are shown on /hotel/partner-api-access)
    staah_partner_base: str = ""
    staah_partner_token_path: str = ""
    staah_partner_ari_path: str = ""
    staah_partner_bookings_path: str = ""
    # Pause between calls to STAAH, seconds. Keep it polite: this is a live channel manager.
    staah_pause: float = 0.6
    # How far ahead the rate calendar is read
    staah_ari_days: int = 120

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
