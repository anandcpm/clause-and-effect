"""Application settings, loaded from environment variables / the repo-root .env file.

Every tunable lives here so the app can move from a laptop to a container without code
changes. Relative paths resolve against the repository root, never a hardcoded machine path.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # Providers
    llm_provider: str = "auto"  # openai | mock | auto
    embedding_provider: str = "auto"  # openai | local | auto
    openai_api_key: str = ""
    openai_base_url: str = ""
    llm_model: str = "gpt-4.1-mini"
    llm_temperature: float = 0.1
    llm_aux_model: str = "gpt-4.1-mini"
    embedding_model: str = "text-embedding-3-small"
    # Models offered in the Playground model picker (OpenAI mode only)
    playground_models: str = "gpt-4.1-mini,gpt-4.1-nano,gpt-4.1,gpt-4o-mini"

    # Pricing (USD per 1M tokens)
    llm_price_input_per_1m: float = 0.40
    llm_price_output_per_1m: float = 1.60
    embedding_price_per_1m: float = 0.02

    # RAG
    chunk_size: int = 900
    chunk_overlap: int = 150
    top_k: int = 5
    similarity_threshold: float | None = None
    history_turns: int = 4
    # Enterprise context layer for the Assistant (the Playground lets you toggle both per run)
    enterprise_ranking: bool = True
    guardrails_enabled: bool = True

    # Storage
    data_dir: Path = Path("data/runtime")
    seed_dir: Path = Path("data/seed")

    # Server
    environment: str = "local"  # local | qa | prod: shown as a badge in the UI header (not prod)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"
    log_sensitive_content: bool = False
    auto_seed: bool = True  # on startup: seed an empty database; add new or edited seed docs
    max_upload_mb: int = 15
    # Built React app to serve from FastAPI (the single-container / cloud deployment).
    # Ignored when the folder has no index.html, e.g. in local dev where Vite serves the UI.
    frontend_dist: Path = Path("frontend/dist")

    # Sharing the app beyond your laptop (all off by default for local use) ----------
    # Shared password that guards every /api route except login and the health probe.
    access_password: str = ""
    # Key that signs the access cookie. Blank = derived from ACCESS_PASSWORD.
    session_secret: str = ""
    session_days: int = 7
    # Limits per client IP on the routes that call the LLM (0 = no limit).
    rate_limit_per_minute: int = 0
    rate_limit_per_day: int = 0
    # Daily OpenAI spend cap in USD (UTC day, from logged request costs). Once reached, answers
    # come from the offline mock model until midnight UTC. 0 = no cap.
    daily_budget_usd: float = 0.0
    # False = the Knowledge Hub is read-only (no upload, delete or re-index), so one visitor
    # cannot change the shared demo corpus for everyone else.
    allow_document_changes: bool = True

    @field_validator("similarity_threshold", mode="before")
    @classmethod
    def _blank_is_none(cls, v):
        return None if v in ("", None) else v

    @field_validator("data_dir", "seed_dir", "frontend_dist", mode="after")
    @classmethod
    def _resolve(cls, v: Path) -> Path:
        return v if v.is_absolute() else (REPO_ROOT / v).resolve()

    # Derived ------------------------------------------------------------
    @property
    def resolved_llm_provider(self) -> str:
        if self.llm_provider == "auto":
            return "openai" if self.openai_api_key else "mock"
        return self.llm_provider

    @property
    def resolved_embedding_provider(self) -> str:
        if self.embedding_provider == "auto":
            return "openai" if self.openai_api_key else "local"
        return self.embedding_provider

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def playground_model_list(self) -> list[str]:
        models = [m.strip() for m in self.playground_models.split(",") if m.strip()]
        return list(dict.fromkeys([self.llm_model, *models]))

    @property
    def sqlite_path(self) -> Path:
        return self.data_dir / "clause_effect.db"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.chroma_dir, self.uploads_dir):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
