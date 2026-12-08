from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str
    cors_origins: str = "http://localhost:3000"
    session_ttl_minutes: int = 60
    auth_cookie_name: str = "petora_session"
    auth_rate_limit_attempts: int = 20
    auth_rate_limit_window_seconds: int = 60
    upload_dir: str = "./uploads"
    private_upload_dir: str = "./private_uploads"
    chat_max_image_bytes: int = 5 * 1024 * 1024
    chat_max_voice_bytes: int = 15 * 1024 * 1024
    chat_max_document_bytes: int = 10 * 1024 * 1024
    triage_allow_draft_preview: bool = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
