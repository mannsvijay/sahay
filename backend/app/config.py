"""Application settings, loaded from environment variables / .env.

Model names are never hard-coded in code paths: they come from MODEL_LARGE,
MODEL_SMALL and MODEL_STT because Groq's model list changes over time.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"


class Settings(BaseSettings):
    """All runtime configuration. Every field maps to an env var of the same name (upper-case)."""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR.parent / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- PRD .env.example fields ---
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    model_large: str = "openai/gpt-oss-120b"
    model_small: str = "openai/gpt-oss-20b"
    model_stt: str = "whisper-large-v3"
    fallback_api_key: str = ""
    fallback_base_url: str = ""
    admin_token: str = ""
    allowed_origins: str = "http://localhost:3000"

    # --- Additional settings (documented in DECISIONS.md) ---
    mock_llm: bool = False
    fallback_model_large: str = ""
    fallback_model_small: str = ""
    llm_concurrency: int = 3
    # Reasoning models (gpt-oss, qwen3) spend hidden "thinking" tokens before the answer, and those
    # count against max_tokens. For models whose id starts with one of these prefixes, Sahay hides the
    # reasoning, sets a low reasoning effort (gpt-oss only) and adds a token buffer, so a 3-token YES/NO
    # check still gets an answer. See DECISIONS.md.
    llm_reasoning_model_prefixes: str = "openai/gpt-oss,qwen/"
    llm_reasoning_effort: str = "low"
    llm_reasoning_token_buffer: int = 1024
    llm_max_retries: int = 3
    llm_timeout_seconds: float = 20.0
    llm_cache: bool = True
    llm_cache_ttl_hours: int = 24
    cache_path: str = str(BACKEND_DIR / ".cache" / "llm_cache.sqlite")
    embedding_backend: str = "hash"  # "hash" (offline, tiny) or "sentence_transformers"
    embedding_model: str = "intfloat/multilingual-e5-small"
    session_ttl_minutes: int = 30
    rate_limit_per_minute: int = 30
    max_message_chars: int = 1000
    max_audio_bytes: int = 10 * 1024 * 1024
    data_dir: str = str(DATA_DIR)
    mvp_state: str = "RJ"
    log_level: str = "INFO"
    mock_transcript: str = "Main 45 saal ka kisan hoon, Rajasthan mein 5 bigha zameen hai, saal ki kamai 80 hazar hai"

    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def llm_enabled(self) -> bool:
        """True when a real provider can be called."""
        return (not self.mock_llm) and bool(self.groq_api_key or self.fallback_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()