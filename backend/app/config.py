"""Configuration loader - reads .env from repository root."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    groq_api_key: str = ""
    groq_router_model: str = "openai/gpt-oss-20b"
    groq_grader_model: str = "qwen/qwen3.8-27b"
    groq_smart_model: str = "openai/gpt-oss-120b"

    pinecone_api_key: str = ""
    pinecone_index_name: str = "enterprise-support-kb"
    embedding_model: str = "BAAI/bge-small-en-v1.5"

    tavily_api_key: str = ""
    gemini_api_key: str = ""
    environment: str = "development"
    admin_username: str = "admin"
    admin_password: str = "admin123"

    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
