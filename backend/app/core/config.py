from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, model_validator
from sqlalchemy.engine import make_url

class Settings(BaseSettings):
    email_notifications_enabled: bool = False
    email_provider: str = "resend"
    resend_api_key: str = ""
    email_from_address: str = ""
    email_reply_to: str = ""
    notification_dashboard_url: str = ""
    notification_batch_size: int = Field(default=10, ge=1, le=50)
    notification_worker_interval_seconds: int = Field(default=10, ge=1, le=300)
    notification_max_retries: int = Field(default=4, ge=0, le=10)
    notification_default_cooldown_minutes: int = Field(default=30, ge=0, le=1440)
    notification_daily_global_limit: int = Field(default=90, ge=1, le=10000)
    notification_daily_user_limit: int = Field(default=20, ge=1, le=1000)
    notification_max_age_hours: int = Field(default=12, ge=1, le=23)
    notification_provider_timeout_seconds: int = Field(default=15, ge=1, le=30)

    @property
    def email_configuration_error(self):
        if not self.email_notifications_enabled:
            return "Email notifications are disabled by the operator"
        if self.public_demo:
            return "Email delivery is disabled in public demo mode"
        if self.email_provider != "resend" or not self.resend_api_key.strip():
            return "Email provider is not configured"
        from pydantic import TypeAdapter, EmailStr
        from urllib.parse import urlsplit
        try:
            for value in [self.email_from_address] + ([self.email_reply_to] if self.email_reply_to else []):
                if any(c in value for c in "\r\n<>"):
                    return "Invalid email sender configuration"
                TypeAdapter(EmailStr).validate_python(value)
            url = urlsplit(self.email_dashboard_url)
            if url.scheme not in ({"https"} if self.production else {"https", "http"}) or not url.hostname or url.username or url.password or url.query or url.fragment:
                return "Invalid notification dashboard URL"
        except Exception:
            return "Invalid email sender configuration"
        return ""

    @property
    def email_dashboard_url(self):
        return (self.notification_dashboard_url or self.frontend_origin.split(",")[0]).rstrip("/") + "/"

    environment: str = "development"
    public_demo: bool = False
    demo_email: str = "demo@devpilot.example"
    monitor_enabled: bool = True
    allow_local_monitoring: bool = False
    monitor_allowed_hosts: str = ""
    demo_live_url: str = ""
    monitor_timeout_seconds: float = Field(default=8, ge=1, le=30)
    monitor_concurrency: int = Field(default=4, ge=1, le=16)
    monitor_max_response_bytes: int = Field(default=65536, ge=1024, le=1048576)
    database_url: str = "sqlite:///./devpilot.db"
    secret_key: str = "development-only-change-me"
    access_token_expire_minutes: int = Field(default=60, ge=1, le=1440)
    frontend_origin: str = "http://127.0.0.1:5173"
    monitor_interval_seconds: int = Field(default=30, ge=10, le=3600)
    demo_compose_file: str = "../docker-compose.yml"
    integration_encryption_key: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    @property
    def production(self):
        return self.environment == "production"

    @model_validator(mode="after")
    def validate_configuration(self):
        if self.environment not in {"development", "test", "production"}:
            raise ValueError("Unsupported ENVIRONMENT")
        if self.database_url.startswith(("postgres://", "postgresql://")):
            self.database_url = "postgresql+psycopg://" + self.database_url.split("://", 1)[1]
        if self.production:
            if len(self.secret_key) < 32 or any(x in self.secret_key.lower() for x in ("replace", "development", "change-me")):
                raise ValueError("Production requires a random SECRET_KEY of at least 32 characters")
            url = make_url(self.database_url)
            if url.drivername != "postgresql+psycopg" or url.query.get("sslmode") not in {"require", "verify-full"}:
                raise ValueError("Production requires PostgreSQL with sslmode=require or verify-full")
            if self.allow_local_monitoring:
                raise ValueError("Local monitoring cannot be enabled in production")
            origins = self.frontend_origin.split(",")
            from urllib.parse import urlsplit
            if any(urlsplit(o).scheme != "https" or not urlsplit(o).hostname or urlsplit(o).path or urlsplit(o).query or urlsplit(o).fragment or "*" in o or urlsplit(o).username for o in origins):
                raise ValueError("Production requires explicit HTTPS FRONTEND_ORIGIN values")
            if self.integration_encryption_key:
                from cryptography.fernet import Fernet
                try:
                    Fernet(self.integration_encryption_key.encode())
                except Exception:
                    raise ValueError("Invalid integration encryption key") from None
        return self

settings = Settings()
