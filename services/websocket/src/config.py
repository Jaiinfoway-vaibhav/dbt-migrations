"""Configuration for WebSocket Service."""

import json
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from functools import lru_cache

# Calculate absolute paths for env files
_current_file = Path(__file__).resolve()
_service_dir = _current_file.parent.parent  # services/websocket/
_root_dir = _service_dir.parent.parent  # project root

# Env file paths (absolute)
_root_env = _root_dir / ".env"
_service_env = _service_dir / ".env"


def get_ports_config():
    """Load ports configuration from core package."""
    # Path to ports.json in core package
    core_path = Path(__file__).parent.parent.parent.parent / "packages" / "core" / "ports.json"
    
    if not core_path.exists():
        # Fallback to default ports if file doesn't exist
        return {
            "services": {"websocket": 8004},
            "apps": {"ui": 3001},
            "infrastructure": {"redis": 6379},
        }
    
    with open(core_path, "r", encoding="utf-8") as f:
        return json.load(f)


class Settings(BaseSettings):
    """WebSocket Service configuration."""

    # Service
    service_name: str = "websocket-service"
    host: str = "0.0.0.0"
    port: int = 8004  # Will be overridden by ports.json
    debug: bool = False

    # Redis
    redis_url: str = "redis://localhost:6379"
    redis_enabled: bool = True

    # Agent Service (for future integration)
    agent_service_url: str = "http://localhost:8001"

    # Deepgram for audio transcription
    deepgram_api_key: str = ""

    # Whisper.cpp paths
    whisper_path: str = "/home/jipl/whisper.cpp/build/bin/whisper-cli"
    whisper_model_path: str = "/home/jipl/whisper.cpp/models/ggml-small.bin"

    # Hugging Face token for diarization
    hf_token: str = ""

    # CORS - Allow all origins in development, restrict in production
    # Support both localhost and 127.0.0.1 for common dev ports
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://localhost:3002",
        "http://127.0.0.1:3002",
    ]

    # Database - Use PostgreSQL
    # Check DATABASE_URL first, then fall back to individual components
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "intellibooks"
    postgres_user: str = "admin"
    postgres_password: str = "devpassword123"

    # Clerk
    clerk_secret_key: str = ""

    model_config = ConfigDict(
        env_file=(str(_root_env), str(_service_env)),  # Load root .env first, then local .env overrides
        env_file_encoding="utf-8",
        extra="ignore",  # Ignore extra fields from .env that aren't defined in this model
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Handle DATABASE_URL environment variable (check after pydantic loads env vars)
        import os
        database_url_env = os.getenv("DATABASE_URL", "")
        if database_url_env:
            # Store it for the property to use
            self._database_url = database_url_env
        # Override port from ports.json
        ports_config = get_ports_config()
        if "services" in ports_config and "websocket" in ports_config["services"]:
            self.port = ports_config["services"]["websocket"]

    @property
    def database_url(self) -> str:
        """Get PostgreSQL connection URL."""
        # If DATABASE_URL is explicitly set, use it
        if hasattr(self, '_database_url') and self._database_url:
            return self._database_url
        # Otherwise build from components
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"


@lru_cache()
def get_settings() -> Settings:
    return Settings()

