"""Centralized, validated application configuration via pydantic-settings."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

# pyrefly: ignore[missing-import]
from pydantic import Field
# pyrefly: ignore[missing-import]
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    session_cookie_secure: bool = False
    session_ttl_hours: int = 24
    max_upload_mb: int = 25

    sqlite_db_path: str = "data/storage/lextrace.db"
    corpus_dir: str = "data/corpus"
    upload_dir: str = "data/storage/uploads"
    vector_index_dir: str = "data/storage/vectors"

    embedding_enabled: bool = True
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_cache_dir: str = "data/storage/models"

    llm_provider: Literal["extractive", "gemini", "openai_compat", "ollama"] = "extractive"
    llm_timeout_seconds: int = 30
    llm_max_retries: int = 2

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    openai_compat_base_url: str = ""
    openai_compat_api_key: str = ""
    openai_compat_model: str = ""

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"

    agent_max_iterations: int = 5
    agent_timeout_seconds: int = 45
    retrieval_top_k: int = 8
    rrf_k: int = 60

    allow_external_llm_disclosure_required: bool = True

    seed_admin_email: str = "associate@lextrace.local"
    seed_admin_password: str = "ChangeMe!LexTrace2026"
    seed_admin_name: str = "Senior Associate"

    def resolve_path(self, raw: str) -> Path:
        p = Path(raw)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    @property
    def db_path(self) -> Path:
        return self.resolve_path(self.sqlite_db_path)

    @property
    def corpus_path(self) -> Path:
        return self.resolve_path(self.corpus_dir)

    @property
    def upload_path(self) -> Path:
        return self.resolve_path(self.upload_dir)

    @property
    def vector_path(self) -> Path:
        return self.resolve_path(self.vector_index_dir)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_external_llm(self) -> bool:
        return self.llm_provider in {"gemini", "openai_compat"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
