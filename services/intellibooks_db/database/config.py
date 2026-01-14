"""Database configuration with environment variable support."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")  # Fixed: Docker PostgreSQL runs on 5432
POSTGRES_DB = os.getenv("POSTGRES_DB", "intellibooks")
POSTGRES_USER = os.getenv("POSTGRES_USER", "admin")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "devpassword123")

@dataclass
class DatabaseConfig:
    """PostgreSQL database configuration."""

    host: str = POSTGRES_HOST
    port: int = POSTGRES_PORT  # Docker PostgreSQL on port 5432
    database: str = POSTGRES_DB
    user: str = POSTGRES_USER
    password: str = POSTGRES_PASSWORD
    min_pool_size: int = 2
    max_pool_size: int = 10

    @property
    def dsn(self) -> str:
        """Get the database connection string."""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"


def get_db_config() -> DatabaseConfig:
    """Get database configuration from environment variables.

    Falls back to defaults suitable for local development.
    """
    # Try to load .env from project root
    try:
        from dotenv import load_dotenv

        project_root = Path(__file__).parent.parent.parent.parent
        env_path = project_root / ".env"
        if env_path.exists():
            load_dotenv(env_path)
    except ImportError:
        pass

    return DatabaseConfig(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),  # Fixed: Docker PostgreSQL on port 5432
        database=os.getenv("POSTGRES_DB", "intellibooks"),
        user=os.getenv("POSTGRES_USER", "admin"),
        password=os.getenv("POSTGRES_PASSWORD", "devpassword123"),
        min_pool_size=int(os.getenv("POSTGRES_MIN_POOL_SIZE", "2")),
        max_pool_size=int(os.getenv("POSTGRES_MAX_POOL_SIZE", "10")),
    )
