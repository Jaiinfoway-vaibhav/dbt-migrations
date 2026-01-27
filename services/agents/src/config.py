"""Configuration for Agent Service."""

from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from enum import Enum
from functools import lru_cache
from pathlib import Path

# Calculate absolute paths for env files
_current_file = Path(__file__).resolve()
_service_dir = _current_file.parent.parent  # services/agents/
_root_dir = _service_dir.parent.parent  # project root

# Env file paths (absolute)
_root_env = _root_dir / ".env"
_service_env = _service_dir / ".env"


class WhisperModel(str, Enum):
    TINY = "tiny"
    BASE = "base"
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    OPENROUTER = "openrouter"
    OLLAMA = "ollama"


class Settings(BaseSettings):
    """Agent Service configuration."""

    # Service
    service_name: str = "agent-service"
    host: str = "0.0.0.0"
    port: int = 8001
    debug: bool = False

    # Database
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "intellibooks"
    postgres_user: str = "admin"
    postgres_password: str = "devpassword123"

    @property
    def database_url(self) -> str:
        """Get PostgreSQL connection URL."""
        # If DATABASE_URL environment variable is set, use it (highest priority)
        import os
        env_db_url = os.getenv("DATABASE_URL")
        if env_db_url:
            return env_db_url
        # Otherwise, build from components
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    # Redis
    redis_url: str = "redis://localhost:6379"

    # RAG Service
    rag_service_url: str = "http://localhost:8002"

    # LLM Providers
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    openrouter_api_key: str = ""
    default_llm_provider: LLMProvider = LLMProvider.OPENROUTER
    openrouter_model: str = "anthropic/claude-sonnet-4"
    
    # Ollama Configuration (for local LLM)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:1b-instruct"

    # Deepgram for audio transcription
    deepgram_api_key: str = ""

    # Whisper
    whisper_model: WhisperModel = WhisperModel.BASE

    # Storage
    audio_storage_path: str = "./data/audio"
    upload_storage_path: str = "./data/uploads"
    max_audio_size_mb: int = 100

    # Compliance LLM Settings
    compliance_use_llm: bool = True
    compliance_provider: str = "ollama"  # "ollama" or "openai"
    compliance_llm_model: str = "llama3.2:1b-instruct"  # Ollama model name
    compliance_ollama_url: str = "http://localhost:11434"
    compliance_openai_model: str = "gpt-4o-mini"  # OpenAI model name
    compliance_cache_enabled: bool = True
    compliance_cache_size: int = 1000
    compliance_timeout_seconds: float = 5.0
    compliance_fallback_to_regex: bool = True

    model_config = ConfigDict(
        env_file=(str(_root_env), str(_service_env)),  # Load root .env first, then local .env overrides
        env_file_encoding="utf-8",
        extra="ignore",  # Ignore extra fields from .env file
    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
