from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> parents[3] is the project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="OPENRAG_",
        extra="ignore",
    )

    app_name: str = "OpenRAG API"
    app_version: str = "0.1.0"
    environment: str = "development"
    
    ...
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ]

    ollama_base_url: str = "http://127.0.0.1:11434"
    default_model: str = "llama3.2:3b"
    embedding_model: str = "nomic-embed-text"
    ollama_timeout: float = 120.0

    data_dir: Path = PROJECT_ROOT / "data"
    chunk_size: int = 800
    chunk_overlap: int = 150
    max_distance: float = 0.55
    answer_k: int = 4

    # Phase 6: database and login. Set both in .env
    database_url: str = ""
    secret_key: str = ""
    access_token_expire_minutes: int = 60
    allow_registration: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()