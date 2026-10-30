from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./devpilot.db"
    secret_key: str = "development-only-change-me"
    access_token_expire_minutes: int = 60
    frontend_origin: str = "http://127.0.0.1:5173"
    monitor_interval_seconds: int = 30
    demo_compose_file: str = "../docker-compose.yml"
    integration_encryption_key: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
