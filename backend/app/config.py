from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "AB DEV APP STORE"
    app_env: str = "development"
    secret_key: str = "change-me-before-running"
    database_url: str = "sqlite:///./ab_store.db"
    owner_email: str = "abishekoffical3@gmail.com"
    access_token_minutes: int = 60
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    frontend_origins: str = "http://127.0.0.1:8000,http://localhost:8000"
    max_upload_mb: int = 500
    storage_dir: str = "./storage"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "AB DEV APP STORE <no-reply@example.com>"
    smtp_tls: bool = True
    public_base_url: str = "http://127.0.0.1:8000"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://127.0.0.1:8000/auth/google/callback"
    clamav_host: str = ""
    clamav_port: int = 3310

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def storage_path(self) -> Path:
        return Path(self.storage_dir).resolve()

    @property
    def allowed_origins(self) -> list[str]:
        return [x.strip() for x in self.frontend_origins.split(",") if x.strip()]

settings = Settings()