"""Environment-driven configuration (12-factor). See README for every variable."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "dev-only-insecure-secret-change-me-0123456789"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"  # development | production
    database_url: str = "postgresql+psycopg://erp:erp@localhost:5432/erp"
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/%2F"
    frontend_url: str = "http://localhost:3000"

    # --- auth / sessions ---
    secret_key: str = INSECURE_DEFAULT_SECRET
    access_token_minutes: int = 30
    cookie_secure: bool = False  # set true when served over HTTPS
    cookie_samesite: str = "lax"
    max_failed_attempts: int = 5
    lockout_minutes: int = 15
    reset_token_minutes: int = 30

    # --- rate limiting (slowapi syntax) ---
    rate_limit_enabled: bool = True
    login_rate_limit: str = "10/minute"
    forgot_rate_limit: str = "5/minute"
    default_rate_limit: str = "200/minute"

    # --- seed data ---
    seed_demo_data: bool = True
    demo_password: str = "Demo@Pass123!"
    admin_email: str = "admin@example.com"

    # --- email (worker) ---
    smtp_host: str = ""  # empty -> worker only logs the email
    smtp_port: int = 1025
    smtp_from: str = "no-reply@erp.local"

    def validate_for_runtime(self) -> None:
        if self.app_env == "production" and self.secret_key == INSECURE_DEFAULT_SECRET:
            raise RuntimeError("SECRET_KEY must be set to a strong random value in production")
        if len(self.secret_key) < 32:
            raise RuntimeError("SECRET_KEY must be at least 32 characters")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
