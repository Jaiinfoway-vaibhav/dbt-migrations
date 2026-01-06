"""Configuration management for Daily Briefing Service."""

import os
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""

    # Service config
    service_name: str = "daily-briefing"
    port: int = int(os.getenv("DAILY_BRIEFING_PORT", "8008"))
    host: str = "0.0.0.0"
    debug: bool = os.getenv("DEBUG", "false").lower() == "true"

    # Database
    postgres_host: str = os.getenv("POSTGRES_HOST", "localhost")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5435"))
    postgres_db: str = os.getenv("POSTGRES_DB", "intellibooks")
    postgres_user: str = os.getenv("POSTGRES_USER", "admin")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "devpassword123")

    @property
    def database_url(self) -> str:
        """Get PostgreSQL connection URL."""
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    # Neo4j
    neo4j_uri: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user: str = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password: str = os.getenv("NEO4J_PASSWORD", "devpassword123")

    # Nango OAuth
    nango_secret_key: str = os.getenv("NANGO_SECRET_KEY", "51a1dd9a-396e-4d9a-b84c-cf4146771014")
    nango_api_url: str = "https://api.nango.dev"

    # Other services
    rag_service_url: str = os.getenv("RAG_SERVICE_URL", "http://localhost:8002")
    context_aggregator_url: str = os.getenv("CONTEXT_AGGREGATOR_URL", "http://localhost:8006")
    mcp_gateway_url: str = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")

    # Storage paths (use local paths for development, /data for Docker)
    attachment_storage_path: str = os.getenv("ATTACHMENT_STORAGE_PATH", "./data/daily-briefing/attachments")
    json_export_path: str = os.getenv("JSON_EXPORT_PATH", "./data/daily-briefing/exports")

    # LLM
    openai_api_key: Optional[str] = os.getenv("OPENAI_API_KEY")
    anthropic_api_key: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
    openrouter_api_key: Optional[str] = os.getenv("OPENROUTER_API_KEY")

    # Scheduler
    daily_briefing_hour: int = 9  # 9 AM
    daily_briefing_minute: int = 0

    # Data retention
    activity_retention_days: int = 90
    json_export_retention_days: int = 30

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"  # Ignore extra environment variables


# Global settings instance
settings = Settings()
