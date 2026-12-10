from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class HealthOut(BaseModel):
    status: str
    version: str
    database: str


class AuthSessionOut(BaseModel):
    auth_mode: str
    authenticated: bool


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class StatsOut(BaseModel):
    documents: int = 0
    conversations: int = 0
    pages: int = 0
    chunks: int = 0
    storage_bytes: int = 0


class CollectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None


class CollectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None


class CollectionOut(ORMModel):
    id: str
    name: str
    description: str | None = None
    document_count: int = 0
    created_at: datetime
    updated_at: datetime


class DocumentOut(ORMModel):
    id: str
    filename: str
    collection_id: str | None = None
    mime_type: str
    size_bytes: int
    page_count: int
    pages_processed: int
    chunk_count: int
    status: str
    error: str | None = None
    progress: float
    created_at: datetime
    updated_at: datetime


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    collection_id: str | None = None
    document_ids: list[str] = Field(default_factory=list, max_length=200)


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    collection_id: str | None = None
    document_ids: list[str] | None = Field(default=None, max_length=200)


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


class MessageOut(ORMModel):
    id: str
    role: str
    content: str
    sources: list[dict[str, Any]] = Field(default_factory=list)
    model: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    created_at: datetime


class ConversationOut(ORMModel):
    id: str
    title: str
    collection_id: str | None = None
    document_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut] = Field(default_factory=list)


class SettingsOut(BaseModel):
    provider: str
    chat_model: str
    embedding_model: str
    embedding_dim: int
    chunk_tokens: int
    chunk_overlap: int
    retrieval_top_k: int
    rerank_enabled: bool
    # True only when the user has saved their own provider key in Settings.
    # The key itself is never returned.
    api_key_set: bool
    auth_mode: str
    max_upload_mb: int


MODEL_PATTERN = r"^[\w.\-]+(?:/[\w.\-:]+)+$"


class SettingsUpdate(BaseModel):
    provider: str | None = Field(
        default=None, pattern=r"^(gemini|openai|openrouter|nvidia|nvidia_nim)$"
    )
    chat_model: str | None = Field(
        default=None, min_length=1, max_length=160, pattern=MODEL_PATTERN
    )
    embedding_model: str | None = Field(
        default=None, min_length=1, max_length=160, pattern=MODEL_PATTERN
    )
    embedding_dim: int | None = Field(default=None, ge=64, le=4096)
    chunk_tokens: int | None = Field(default=None, ge=200, le=2000)
    chunk_overlap: int | None = Field(default=None, ge=0, le=500)
    retrieval_top_k: int | None = Field(default=None, ge=1, le=20)
    rerank_enabled: bool | None = None
    # Omit to leave the saved key unchanged. Send a key to save your own,
    # or an empty string to remove the saved key.
    api_key: str | None = Field(default=None, max_length=512)

    @field_validator("provider")
    @classmethod
    def _clean_provider(cls, value: str | None) -> str | None:
        if value == "nvidia_nim":
            return "nvidia"
        return value

    @field_validator("api_key")
    @classmethod
    def _clean_api_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if any(char.isspace() for char in cleaned):
            raise ValueError("The API key cannot contain spaces.")
        return cleaned
