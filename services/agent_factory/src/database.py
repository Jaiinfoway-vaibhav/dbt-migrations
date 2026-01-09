"""Database connection and operations for agent_factory service."""

import logging
import sys
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Add intellibooks_db module to path (same pattern as websocket service)
# __file__ = services/agent_factory/src/database.py
# parent.parent.parent = services/
services_path = Path(__file__).parent.parent.parent
intellibooks_db_path = services_path / "intellibooks_db"
if intellibooks_db_path.exists() and str(services_path) not in sys.path:
    sys.path.insert(0, str(services_path))
    logger.info(f"Added {services_path} to sys.path for intellibooks_db")

# Import from shared intellibooks_db module
try:
    from intellibooks_db.database import get_db_pool, close_db_pool, ensure_schema
    DB_AVAILABLE = True
except ImportError as e:
    logger.warning(f"intellibooks_db module not available: {e}")
    DB_AVAILABLE = False
    get_db_pool = None
    close_db_pool = None
    ensure_schema = None


# Re-export close_db_pool if available
if DB_AVAILABLE:
    # Use the shared close_db_pool function
    pass
else:
    async def close_db_pool() -> None:
        """Close the database connection pool (fallback)."""
        logger.warning("Database not available")


async def execute_sql(sql: str, *args) -> str:
    """Execute SQL statement. Returns status."""
    if not DB_AVAILABLE:
        raise RuntimeError("Database module not available")
    
    pool = await get_db_pool()
    if pool is None:
        raise RuntimeError("Database not available")

    async with pool.acquire() as conn:
        return await conn.execute(sql, *args)


async def fetch_one(query: str, *args) -> Optional[dict]:
    """Fetch one row from database."""
    if not DB_AVAILABLE:
        raise RuntimeError("Database module not available")
    
    pool = await get_db_pool()
    if pool is None:
        raise RuntimeError("Database not available")

    async with pool.acquire() as conn:
        row = await conn.fetchrow(query, *args)
        if row:
            return {k: v for k, v in row.items()}
        return None


async def fetch_all(query: str, *args) -> list:
    """Fetch all rows from database."""
    if not DB_AVAILABLE:
        raise RuntimeError("Database module not available")
    
    pool = await get_db_pool()
    if pool is None:
        raise RuntimeError("Database not available")

    async with pool.acquire() as conn:
        rows = await conn.fetch(query, *args)
        return [{k: v for k, v in row.items()} for row in rows]


async def init_schema() -> bool:
    """Initialize database schema.
    
    This function ensures all required schema files are applied.
    It checks for migration tracker and applies missing migrations.
    """
    if not DB_AVAILABLE:
        logger.warning("Cannot initialize schema - database module not available")
        return False
    
    pool = await get_db_pool()
    if pool is None:
        logger.warning("Cannot initialize schema - database not available")
        return False

    try:
        async with pool.acquire() as conn:
            # First ensure base schema exists (from intellibooks_db)
            await ensure_schema()
            
            # Check if migration tracker exists
            migration_tracker_exists = await conn.fetchval("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables
                    WHERE table_name = 'schema_migrations'
                )
            """)
            
            if not migration_tracker_exists:
                # Create migration tracker first
                migration_tracker_path = Path(__file__).parent.parent.parent.parent / \
                    "infrastructure" / "docker" / "init-scripts" / "03_migration_tracker.sql"
                if migration_tracker_path.exists():
                    tracker_sql = migration_tracker_path.read_text()
                    await conn.execute(tracker_sql)
                    logger.info("✅ Migration tracker created")
            
            # Check and apply daily briefing schema if needed
            daily_briefing_applied = await conn.fetchval(
                "SELECT migration_applied($1)", "02_daily_briefing_schema.sql"
            ) if migration_tracker_exists else False
            
            if not daily_briefing_applied:
                daily_briefing_path = Path(__file__).parent.parent.parent.parent / \
                    "infrastructure" / "docker" / "init-scripts" / "02_daily_briefing_schema.sql"
                if daily_briefing_path.exists():
                    daily_briefing_sql = daily_briefing_path.read_text()
                    await conn.execute(daily_briefing_sql)
                    await conn.execute(
                        "SELECT mark_migration_applied($1)", "02_daily_briefing_schema.sql"
                    )
                    logger.info("✅ Daily briefing schema applied")
            
            # Check and apply sharing migration if needed
            sharing_applied = await conn.fetchval(
                "SELECT migration_applied($1)", "02_add_sharing_to_chat_sessions.sql"
            ) if migration_tracker_exists else False
            
            if not sharing_applied:
                sharing_path = Path(__file__).parent.parent.parent.parent / \
                    "infrastructure" / "docker" / "init-scripts" / "02_add_sharing_to_chat_sessions.sql"
                if sharing_path.exists():
                    sharing_sql = sharing_path.read_text()
                    await conn.execute(sharing_sql)
                    await conn.execute(
                        "SELECT mark_migration_applied($1)", "02_add_sharing_to_chat_sessions.sql"
                    )
                    logger.info("✅ Sharing schema applied")
            
            # Then add agent_factory specific schema
            agent_factory_applied = await conn.fetchval(
                "SELECT migration_applied($1)", "agent_factory_schema.sql"
            ) if migration_tracker_exists else False
            
            if not agent_factory_applied:
                schema_path = Path(__file__).parent.parent.parent.parent / \
                    "infrastructure" / "docker" / "init-scripts" / "agent_factory_schema.sql"

                if schema_path.exists():
                    schema_sql = schema_path.read_text()
                    await conn.execute(schema_sql)
                    await conn.execute(
                        "SELECT mark_migration_applied($1)", "agent_factory_schema.sql"
                    )
                    logger.info("✅ Agent factory schema initialized")
                else:
                    logger.warning(f"Schema file not found: {schema_path}")
                    return False
            else:
                logger.info("✅ Agent factory schema already applied")
            
            return True
    except Exception as e:
        logger.error(f"Failed to initialize schema: {e}", exc_info=True)
        return False

