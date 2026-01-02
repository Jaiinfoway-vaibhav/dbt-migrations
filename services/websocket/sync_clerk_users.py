#!/usr/bin/env python3
"""Script to sync all users from Clerk to the local database."""

import sys
import asyncio
import logging
from pathlib import Path

# Add the src directory to the path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.models.db import SessionLocal, init_db
from src.services.user_sync import sync_users_from_clerk

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    """Main function to sync users from Clerk."""
    logger.info("Starting Clerk user sync...")
    
    # Initialize database tables if needed
    try:
        init_db()
        logger.info("✅ Database tables initialized")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return 1
    
    # Get database session
    db = SessionLocal()
    
    try:
        # Sync users from Clerk
        result = await sync_users_from_clerk(db)
        
        logger.info("=" * 60)
        logger.info("Sync completed successfully!")
        logger.info(f"  New users synced: {result['synced']}")
        logger.info(f"  Users updated: {result['updated']}")
        logger.info(f"  Errors: {result['errors']}")
        logger.info(f"  Users marked inactive: {result.get('inactive', 0)}")
        logger.info("=" * 60)
        
        return 0
    except Exception as e:
        logger.error(f"Failed to sync users: {e}", exc_info=True)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)

