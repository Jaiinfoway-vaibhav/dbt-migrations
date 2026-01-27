"""Track last fetch times for agent-specific knowledge base data."""

import logging
from datetime import datetime, timedelta
from typing import Optional

from .database import fetch_one, execute_sql

logger = logging.getLogger(__name__)

# Table name for tracking fetch times
FETCH_TRACKING_TABLE = "agent_data_fetch_tracking"


async def init_fetch_tracking_table():
    """Initialize the fetch tracking table if it doesn't exist."""
    try:
        await execute_sql(
            f"""
            CREATE TABLE IF NOT EXISTS {FETCH_TRACKING_TABLE} (
                user_id VARCHAR(255) NOT NULL,
                agent_id VARCHAR(255) NOT NULL,
                last_fetch_timestamp TIMESTAMP NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, agent_id)
            )
            """
        )
        logger.info(f"Initialized {FETCH_TRACKING_TABLE} table")
    except Exception as e:
        logger.warning(f"Could not initialize fetch tracking table (may already exist): {e}")


async def get_last_fetch_time(user_id: str, agent_id: str) -> Optional[datetime]:
    """
    Get the last fetch time for a user+agent combination.
    
    Args:
        user_id: User ID
        agent_id: Agent ID
    
    Returns:
        Last fetch timestamp or None if no record exists
    """
    try:
        row = await fetch_one(
            f"""
            SELECT last_fetch_timestamp
            FROM {FETCH_TRACKING_TABLE}
            WHERE user_id = $1 AND agent_id = $2
            """,
            user_id,
            agent_id
        )
        
        if row:
            return row.get("last_fetch_timestamp")
        return None
        
    except Exception as e:
        logger.error(f"Error getting last fetch time for user {user_id}, agent {agent_id}: {e}")
        return None


async def update_last_fetch_time(user_id: str, agent_id: str, timestamp: Optional[datetime] = None):
    """
    Update the last fetch time for a user+agent combination.
    
    Args:
        user_id: User ID
        agent_id: Agent ID
        timestamp: Timestamp to set (defaults to current time)
    """
    if timestamp is None:
        timestamp = datetime.utcnow()
    
    try:
        await execute_sql(
            f"""
            INSERT INTO {FETCH_TRACKING_TABLE} (user_id, agent_id, last_fetch_timestamp, updated_at)
            VALUES ($1, $2, $3, CURRENT_TIMESTAMP)
            ON CONFLICT (user_id, agent_id)
            DO UPDATE SET
                last_fetch_timestamp = EXCLUDED.last_fetch_timestamp,
                updated_at = CURRENT_TIMESTAMP
            """,
            user_id,
            agent_id,
            timestamp
        )
        logger.debug(f"Updated last fetch time for user {user_id}, agent {agent_id}: {timestamp}")
        
    except Exception as e:
        logger.error(f"Error updating last fetch time for user {user_id}, agent {agent_id}: {e}")


async def should_fetch_data(user_id: str, agent_id: str, cache_hours: int = 1) -> bool:
    """
    Check if data should be fetched based on last fetch time.
    
    Args:
        user_id: User ID
        agent_id: Agent ID
        cache_hours: Number of hours to cache data (default: 1)
    
    Returns:
        True if data should be fetched, False if cached data is still fresh
    """
    last_fetch = await get_last_fetch_time(user_id, agent_id)
    
    if last_fetch is None:
        # No record exists, should fetch
        return True
    
    # Check if last fetch is older than cache_hours
    cache_threshold = datetime.utcnow() - timedelta(hours=cache_hours)
    
    # Handle timezone-aware vs timezone-naive datetimes
    if last_fetch.tzinfo is not None:
        # Make timezone-aware comparison
        cache_threshold = cache_threshold.replace(tzinfo=last_fetch.tzinfo)
    
    should_fetch = last_fetch < cache_threshold
    
    if should_fetch:
        logger.debug(f"Should fetch data for user {user_id}, agent {agent_id} (last fetch: {last_fetch}, threshold: {cache_threshold})")
    else:
        logger.debug(f"Using cached data for user {user_id}, agent {agent_id} (last fetch: {last_fetch})")
    
    return should_fetch
