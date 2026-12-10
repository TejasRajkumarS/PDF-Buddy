from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "PDF Buddy"
    version: str = "0.1.0"

    data_dir: Path = BASE_DIR / "data"

    # No API key lives here. Users bring their own key for the provider they
    # pick in Settings, and it is stored in the app database, never in .env.
    chat_model: str = "gemini/gemini-3.5-flash-lite"
    embedding_model: str = "gemini/gemini-embedding-001"
    embedding_dim: int = 1536

    chunk_tokens: int = 700
    chunk_overlap: int = 105
    retrieval_top_k: int = 6
    retrieval_candidates: int = 30
    rerank_enabled: bool = True

    max_upload_mb: int = 100
    tesseract_cmd: str = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    flashrank_cache_dir: Path | None = None

    auth_mode: Literal["local", "password"] = "local"
    app_password: str | None = None
    session_secret: str | None = None
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @field_validator("data_dir")
    @classmethod
    def _resolve_data_dir(cls, value: Path) -> Path:
        return value if value.is_absolute() else (BASE_DIR / value).resolve()

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def ranker_cache_dir(self) -> Path:
        return self.flashrank_cache_dir or Path("/tmp")

    @property
    def lancedb_dir(self) -> Path:
        return self.data_dir / "lancedb"

    @property
    def sqlite_path(self) -> Path:
        return self.data_dir / "pdfbuddy.db"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.sqlite_path.as_posix()}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.uploads_dir, self.lancedb_dir):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
