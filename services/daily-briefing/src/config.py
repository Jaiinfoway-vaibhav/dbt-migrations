"""Configuration management for Daily Briefing Service."""

import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import ConfigDict

# Calculate absolute paths for env files
_current_file = Path(__file__).resolve()
_service_dir = _current_file.parent.parent  # services/daily-briefing/
_root_dir = _service_dir.parent.parent  # project root

# Env file paths (absolute)
_root_env = _root_dir / ".env"
_service_env = _service_dir / ".env"


class Settings(BaseSettings):
    """Application settings."""

    # Service config
    service_name: str = "daily-briefing"
    port: int = 8015
    host: str = "0.0.0.0"
    debug: bool = False

    # Database - Use DATABASE_URL if provided, otherwise build from components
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

    # Neo4j
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "devpassword123"
    neo4j_database: str = "neo4j"

    # Nango OAuth
    nango_secret_key: str = "51a1dd9a-396e-4d9a-b84c-cf4146771014"
    nango_api_url: str = "https://api.nango.dev"

    # Other services
    rag_service_url: str = "http://localhost:8002"
    context_aggregator_url: str = "http://localhost:8006"
    mcp_gateway_url: str = "http://localhost:8005"

    # Storage paths (use local paths for development, /data for Docker)
    attachment_storage_path: str = "../data/daily-briefing/attachments"
    json_export_path: str = "../data/daily-briefing/exports"

    # LLM
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    openrouter_model: str = "anthropic/claude-sonnet-4"
    default_llm_provider: str = "openrouter"

    # Development/Testing
    use_synthetic_data: bool = False  # Set to True to use fake data instead of MCP/Nango API calls

    # Scheduler
    daily_briefing_hour: int = 9  # 9 AM
    daily_briefing_minute: int = 0

    # Data retention
    activity_retention_days: int = 90
    json_export_retention_days: int = 30

    model_config = ConfigDict(
        env_file=(str(_root_env), str(_service_env)),  # Load root .env first, then local .env overrides
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # Ignore extra environment variables
    )


# Global settings instance
settings = Settings()
