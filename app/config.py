"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed settings for the HR/IT Helpdesk Agent."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Provider selection: "auto", "gemini", or "openai"
    llm_provider: str = "auto"

    # Google Gemini (Free Tier supported)
    gemini_api_key: str = ""
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"

    # Voice TTS: "auto", "edge", or "openai"
    tts_provider: str = "auto"
    edge_tts_voice: str = "en-US-AriaNeural"

    # OpenAI (Optional)
    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_stt_model: str = "whisper-1"
    openai_tts_model: str = "tts-1"
    openai_tts_voice: str = "alloy"

    database_url: str = "postgresql://postgres:postgres@localhost:5432/helpdesk"

    enable_llm_guardrail: bool = True

    monday_api_key: str = ""
    monday_board_id: str = ""

    policy_dir: str = str(PROJECT_ROOT / "data" / "policies")

    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    @property
    def has_gemini_key(self) -> bool:
        key = (self.gemini_api_key or "").strip()
        return bool(key) and not key.startswith("your-gemini-")

    @property
    def has_openai_key(self) -> bool:
        key = (self.openai_api_key or "").strip()
        return bool(key) and not key.startswith("sk-your-")

    @property
    def active_llm_provider(self) -> Literal["gemini", "openai", "none"]:
        pref = (self.llm_provider or "auto").strip().lower()
        if pref == "gemini":
            return "gemini" if self.has_gemini_key else "none"
        if pref == "openai":
            return "openai" if self.has_openai_key else "none"
        if self.has_gemini_key:
            return "gemini"
        if self.has_openai_key:
            return "openai"
        return "none"

    @property
    def has_llm_key(self) -> bool:
        return self.active_llm_provider != "none"

    @property
    def active_tts_provider(self) -> Literal["edge", "openai"]:
        pref = (self.tts_provider or "auto").strip().lower()
        if pref == "openai" and self.has_openai_key:
            return "openai"
        if pref == "edge":
            return "edge"
        return "openai" if (self.active_llm_provider == "openai" and self.has_openai_key) else "edge"

    @property
    def has_monday_config(self) -> bool:
        return bool((self.monday_api_key or "").strip() and (self.monday_board_id or "").strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
