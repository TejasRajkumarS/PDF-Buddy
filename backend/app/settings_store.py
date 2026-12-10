from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import AppSetting

PROVIDERS = {"gemini", "openai", "openrouter", "nvidia"}

# LiteLLM routes NVIDIA models with the "nvidia_nim" prefix. Map it to the
# canonical provider id used in Settings.
PROVIDER_PREFIX_ALIASES = {"nvidia_nim": "nvidia"}

EDITABLE_KEYS = {
    "provider",
    "chat_model",
    "embedding_model",
    "embedding_dim",
    "chunk_tokens",
    "chunk_overlap",
    "retrieval_top_k",
    "rerank_enabled",
    "api_key",
    # Legacy row written by the Gemini-only settings UI. Read once for
    # migration, then replaced by "api_key" on the next save.
    "gemini_api_key",
}

API_KEY_KEYS = {"api_key", "gemini_api_key"}


def get_overrides(db: Session) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for row in db.scalars(select(AppSetting)).all():
        if row.key not in EDITABLE_KEYS:
            continue
        try:
            overrides[row.key] = json.loads(row.value) if row.value is not None else None
        except json.JSONDecodeError:
            continue
    return overrides


def _user_api_key(overrides: dict[str, Any]) -> str | None:
    for key in ("api_key", "gemini_api_key"):
        value = overrides.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def get_api_key(db: Session) -> str | None:
    """The key the user saved in Settings for their chosen provider.

    There is no environment fallback: no API key is read from .env or the
    process environment. The saved key is never included in API responses.
    Callers get it here server-side only.
    """
    return _user_api_key(get_overrides(db))


def _derive_provider(overrides: dict[str, Any], chat_model: str) -> str:
    provider = overrides.get("provider")
    if isinstance(provider, str):
        canonical = PROVIDER_PREFIX_ALIASES.get(provider, provider)
        if canonical in PROVIDERS:
            return canonical
    prefix = chat_model.split("/", 1)[0] if "/" in chat_model else ""
    prefix = PROVIDER_PREFIX_ALIASES.get(prefix, prefix)
    return prefix if prefix in PROVIDERS else "gemini"


def get_effective(db: Session) -> dict[str, Any]:
    overrides = get_overrides(db)
    chat_model = overrides.get("chat_model", settings.chat_model)
    user_key = _user_api_key(overrides)
    return {
        "provider": _derive_provider(overrides, str(chat_model)),
        "chat_model": chat_model,
        "embedding_model": overrides.get("embedding_model", settings.embedding_model),
        "embedding_dim": overrides.get("embedding_dim", settings.embedding_dim),
        "chunk_tokens": overrides.get("chunk_tokens", settings.chunk_tokens),
        "chunk_overlap": overrides.get("chunk_overlap", settings.chunk_overlap),
        "retrieval_top_k": overrides.get("retrieval_top_k", settings.retrieval_top_k),
        "rerank_enabled": overrides.get("rerank_enabled", settings.rerank_enabled),
        "api_key_set": bool(user_key),
        "auth_mode": settings.auth_mode,
        "max_upload_mb": settings.max_upload_mb,
    }


def _delete_setting(db: Session, key: str) -> None:
    row = db.get(AppSetting, key)
    if row is not None:
        db.delete(row)


def update_settings(db: Session, updates: dict[str, Any]) -> dict[str, Any]:
    for key, value in updates.items():
        if key not in EDITABLE_KEYS or value is None:
            continue
        if key in API_KEY_KEYS:
            # An empty string removes the saved key. No key is stored in .env,
            # so after removal the app has no key until the user saves a new one.
            cleaned = value.strip() if isinstance(value, str) else ""
            if not cleaned:
                _delete_setting(db, "api_key")
                _delete_setting(db, "gemini_api_key")
                continue
            _delete_setting(db, "gemini_api_key")
            row = db.get(AppSetting, "api_key")
            if row is None:
                row = AppSetting(key="api_key")
                db.add(row)
            row.value = json.dumps(cleaned)
            continue
        row = db.get(AppSetting, key)
        if row is None:
            row = AppSetting(key=key)
            db.add(row)
        row.value = json.dumps(value)
    db.commit()
    return get_effective(db)
