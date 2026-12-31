
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_env: str = "development"
    app_secret_key: str = "change-this-secret-key"
    database_url: str = f"sqlite:///{BASE_DIR / 'interviewer.db'}"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    beyond_presence_api_key: str = ""
    beyond_presence_avatar_id: str = ""
    upload_dir: str = str(BASE_DIR / "uploads")
    max_upload_size_mb: int = 5

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

