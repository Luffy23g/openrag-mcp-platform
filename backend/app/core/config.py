from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="OPENRAG_",
        extra="ignore",
    )

    app_name: str = "OpenRAG API"
    app_version: str = "0.1.0"
    environment: str = "development"
    cors_origins: list[str] = ["http://localhost:3000"]

    ollama_base_url: str = "http://127.0.0.1:11434"
    default_model: str = "llama3.2:3b"
    embedding_model: str = "nomic-embed-text"
    ollama_timeout: float = 120.0


@lru_cache
def get_settings() -> Settings:
    return Settings()