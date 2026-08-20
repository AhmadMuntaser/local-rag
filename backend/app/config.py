"""Central application settings loaded from environment / `.env`.

Pydantic-v2 ``BaseSettings`` mirroring ``.env.example``. Exposes a plain
module-level singleton ``settings`` plus a ``get_settings()`` accessor (no
``@lru_cache`` — kept intentionally simple). Model tags are never hardcoded
elsewhere; always read them from here.
"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo layout: this file lives at backend/app/config.py -> repo root is 3 levels up.
_BACKEND_DIR = Path(__file__).resolve().parent.parent  # .../backend


class Settings(BaseSettings):
    """Typed application configuration.

    Defaults mirror ``.env.example`` so importing without a ``.env`` yields
    sensible, safe, localhost-only values.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Models
    gen_model: str = "qwen3:14b"
    embed_model: str = "bge-m3"

    # Ollama (sole external target)
    ollama_base_url: str = "http://localhost:11434"

    # Backend server
    backend_host: str = "127.0.0.1"
    backend_port: int = 9100

    # Data storage
    data_dir: str = "./data"

    # Upload limits
    max_upload_mb: int = 50

    # Retrieval / chunking
    top_k: int = 6
    similarity_floor: float = 0.35
    chunk_size: int = 1000
    chunk_overlap: int = 150
    chat_history_turns: int = 8

    # Auth
    app_password: str = "change-me"
    session_secret: str = "please-generate-a-random-secret"

    # CORS (comma-separated string parsed to list)
    cors_origins: str = "http://127.0.0.1:5173"

    # ------------------------------------------------------------------ #
    # Derived paths
    # ------------------------------------------------------------------ #
    @property
    def data_root(self) -> Path:
        """Absolute path to the data directory.

        Relative ``DATA_DIR`` values are resolved against the ``backend/`` dir so
        the app behaves the same regardless of the current working directory.
        """
        p = Path(self.data_dir)
        if not p.is_absolute():
            p = (_BACKEND_DIR / p).resolve()
        return p

    @property
    def originals_dir(self) -> str:
        return str(self.data_root / "originals")

    @property
    def outputs_dir(self) -> str:
        return str(self.data_root / "outputs")

    @property
    def chroma_dir(self) -> str:
        return str(self.data_root / "chroma")

    @property
    def db_path(self) -> str:
        return str(self.data_root / "app.db")

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def ensure_dirs(self) -> None:
        """Create all data subdirectories idempotently."""
        for d in (self.originals_dir, self.outputs_dir, self.chroma_dir):
            os.makedirs(d, exist_ok=True)

    @field_validator("max_upload_mb", "top_k", "chunk_size", "chunk_overlap", "chat_history_turns")
    @classmethod
    def _positive_int(cls, v: int) -> int:
        if v < 0:
            raise ValueError("must be non-negative")
        return v


# Module-level singleton.
settings = Settings()


def get_settings() -> Settings:
    """Return the module-level settings singleton."""
    return settings
