"""Configuration loader - .env from repo root."""

import os

import pathlib
from pydantic_settings import BaseSettings, SettingsConfigDict





class Settings(BaseSettings):

    groq_api_key: str = os.getenv("GROQ_API_KEY", "")

    groq_router_model: str = os.getenv("GROQ_ROUTER_MODEL", "openai/gpt-oss-20b")

    groq_grader_model: str = os.getenv("GROQ_GRADER_MODEL", "qwen/qwen3.8-27b")

    groq_smart_model: str = os.getenv("GROQ_SMART_MODEL", "openai/gpt-oss-120b")

    pinecone_api_key: str = os.getenv("PINECONE_API_KEY", "")

    pinecone_index_name: str = os.getenv("PINECONE_INDEX_NAME", "enterprise-rag")

    embedding_model: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")

    tavily_api_key: str = os.getenv("TAVILY_API_KEY", "")

    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")

    environment: str = os.getenv("ENVIRONMENT", "development")



    model_config = {"env_file": str(pathlib.Path(__file__).resolve().parents[2] / ".env")}





settings = Settings()

