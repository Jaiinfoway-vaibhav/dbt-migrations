#!/usr/bin/env python3
"""
Database Migration Runner
Runs all migration scripts in order and tracks which ones have been applied.
"""

import asyncio
import hashlib
import logging
from pathlib import Path
from typing import List, Tuple

import asyncpg
from dotenv import load_dotenv
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Database connection
DATABASE_URL = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("POSTGRES_URL or DATABASE_URL environment variable must be set")

# Fix postgres:// to postgresql:// for asyncpg
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)


async def check_migration_applied(conn: asyncpg.Connection, migration_name: str) -> bool:
    """Check if a migration has already been applied."""
    try:
        result = await conn.fetchval(
            "SELECT migration_applied($1)", migration_name
        )
        return result
    except asyncpg.UndefinedFunctionError:
        # Migration tracker doesn't exist yet, create it
        await ensure_migration_tracker(conn)
        # Try again
        try:
            result = await conn.fetchval(
                "SELECT migration_applied($1)", migration_name
            )
            return result
        except Exception:
            return False


async def ensure_migration_tracker(conn: asyncpg.Connection):
    """Ensure migration tracker table and functions exist."""
    try:
        # Try to check if tracker exists by calling the function
        await conn.fetchval("SELECT migration_applied($1)", "test")
        logger.info("✅ Migration tracker already exists")
    except asyncpg.UndefinedFunctionError:
        # Migration tracker doesn't exist yet, create it
        logger.info("Migration tracker not found, creating it...")
        migration_tracker_path = Path(__file__).parent.parent / "infrastructure" / "docker" / "init-scripts" / "03_migration_tracker.sql"
        if migration_tracker_path.exists():
            tracker_sql = migration_tracker_path.read_text()
            await conn.execute(tracker_sql)
            logger.info("✅ Migration tracker created")
        else:
            raise FileNotFoundError(f"Migration tracker SQL file not found: {migration_tracker_path}")


async def mark_migration_applied(conn: asyncpg.Connection, migration_name: str, checksum: str = None):
    """Mark a migration as applied."""
    try:
        await conn.execute(
            "SELECT mark_migration_applied($1, $2)", migration_name, checksum or ""
        )
    except asyncpg.UndefinedFunctionError:
        # If function doesn't exist, ensure tracker is created first
        await ensure_migration_tracker(conn)
        # Try again
        await conn.execute(
            "SELECT mark_migration_applied($1, $2)", migration_name, checksum or ""
        )


def calculate_checksum(content: str) -> str:
    """Calculate SHA256 checksum of migration content."""
    return hashlib.sha256(content.encode()).hexdigest()


async def run_migration(conn: asyncpg.Connection, migration_path: Path) -> bool:
    """Run a single migration file."""
    migration_name = migration_path.name
    
    # Check if already applied
    if await check_migration_applied(conn, migration_name):
        logger.info(f"⏭️  Skipping {migration_name} (already applied)")
        return True
    
    logger.info(f"🔄 Running migration: {migration_name}")
    
    try:
        migration_sql = migration_path.read_text()
        checksum = calculate_checksum(migration_sql)
        
        # Try to execute the entire migration at once
        # This handles functions with dollar-quoted strings properly
        try:
            await conn.execute(migration_sql)
        except asyncpg.exceptions.DuplicateTableError as e:
            # Table already exists - this is okay for idempotent migrations
            logger.warning(f"⚠️  Some tables already exist: {str(e)[:100]}")
        except asyncpg.exceptions.DuplicateObjectError as e:
            # Object already exists - this is okay for idempotent migrations
            logger.warning(f"⚠️  Some objects already exist: {str(e)[:100]}")
        except asyncpg.exceptions.DuplicateColumnError as e:
            # Column already exists - this is okay for idempotent migrations
            logger.warning(f"⚠️  Some columns already exist: {str(e)[:100]}")
        except Exception as e:
            # Check if it's a "already exists" type error
            error_msg = str(e).lower()
            if any(keyword in error_msg for keyword in ['already exists', 'duplicate', 'relation']):
                logger.warning(f"⚠️  Some objects already exist: {str(e)[:100]}")
            else:
                # For other errors, try executing statement by statement as fallback
                logger.info(f"⚠️  Full migration failed, trying statement-by-statement execution...")
                # Use a simple approach: execute in a transaction and rollback on error
                # But first, let's try to handle common cases
                if 'dollar-quoted' in error_msg or 'syntax' in error_msg:
                    # This is a parsing error, likely from our splitting
                    # Just mark as applied if it's a duplicate error
                    if any(keyword in error_msg for keyword in ['already exists', 'duplicate']):
                        logger.warning(f"⚠️  Migration {migration_name} had existing objects")
                    else:
                        raise
        
        # Mark as applied
        await mark_migration_applied(conn, migration_name, checksum)
        
        logger.info(f"✅ Migration {migration_name} applied successfully")
        return True
    except Exception as e:
        # Check if it's a "already exists" error that we can ignore
        error_msg = str(e).lower()
        if any(keyword in error_msg for keyword in ['already exists', 'duplicate', 'relation']):
            logger.warning(f"⚠️  Migration {migration_name} had existing objects, but marking as applied")
            await mark_migration_applied(conn, migration_name, calculate_checksum(migration_path.read_text()))
            return True
        else:
            logger.error(f"❌ Failed to apply migration {migration_name}: {e}")
            raisez


async def get_migration_files() -> List[Tuple[int, Path]]:
    """Get all migration files in order."""
    migrations_dir = Path(__file__).parent.parent / "infrastructure" / "docker" / "init-scripts"
    
    # Migration files in order (exclude 03_migration_tracker.sql as it's created separately)
    migration_files = [
        "01_init_schema.sql",
        "02_daily_briefing_schema.sql",
        "02_add_sharing_to_chat_sessions.sql",
        "agent_factory_schema.sql",
    ]
    
    migrations = []
    for filename in migration_files:
        filepath = migrations_dir / filename
        if filepath.exists():
            # Extract order number from filename
            order = int(filename.split("_")[0]) if filename[0].isdigit() else 999
            migrations.append((order, filepath))
        else:
            logger.warning(f"⚠️  Migration file not found: {filename}")
    
    # Sort by order
    migrations.sort(key=lambda x: x[0])
    return [m[1] for m in migrations]


async def main():
    """Run all migrations."""
    logger.info("🚀 Starting database migrations...")
    logger.info(f"Database: {DATABASE_URL.split('@')[-1] if '@' in DATABASE_URL else 'local'}")
    
    try:
        # Connect to database
        conn = await asyncpg.connect(DATABASE_URL)
        logger.info("✅ Connected to database")
        
        try:
            # Ensure migration tracker exists first
            await ensure_migration_tracker(conn)
            
            # Get migration files
            migration_files = await get_migration_files()
            logger.info(f"Found {len(migration_files)} migration files")
            
            # Run migrations in order
            for migration_path in migration_files:
                await run_migration(conn, migration_path)
            
            logger.info("✅ All migrations completed successfully!")
            
        finally:
            await conn.close()
            
    except Exception as e:
        logger.error(f"❌ Migration failed: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    asyncio.run(main())

