"""Redis client for meeting session storage and background processing."""

import json
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
import redis.asyncio as aioredis
from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Global Redis connection pool
_redis_client: Optional[aioredis.Redis] = None


async def get_redis_client() -> aioredis.Redis:
    """Get or create Redis client."""
    global _redis_client
    
    if _redis_client is None:
        if not settings.redis_enabled:
            raise RuntimeError("Redis is not enabled in settings")
        
        try:
            _redis_client = await aioredis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
            # Test connection
            await _redis_client.ping()
            logger.info("Connected to Redis successfully")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    return _redis_client


async def close_redis_client():
    """Close Redis connection."""
    global _redis_client
    if _redis_client:
        await _redis_client.close()
        _redis_client = None
        logger.info("Redis connection closed")


# Redis key prefixes
SESSION_PREFIX = "meeting:session:"
CHUNK_QUEUE_PREFIX = "meeting:chunks:"
PROCESSING_STATE_PREFIX = "meeting:processing:"
METADATA_PREFIX = "meeting:metadata:"
DB_CONFIG_PREFIX = "analytics:db_config:"


async def save_session(session_id: str, session_data: Dict[str, Any]) -> None:
    """Save session data to Redis."""
    redis = await get_redis_client()
    key = f"{SESSION_PREFIX}{session_id}"
    await redis.setex(key, 86400 * 7, json.dumps(session_data))  # 7 days TTL


async def get_session(session_id: str) -> Optional[Dict[str, Any]]:
    """Get session data from Redis."""
    redis = await get_redis_client()
    key = f"{SESSION_PREFIX}{session_id}"
    data = await redis.get(key)
    if data:
        return json.loads(data)
    return None


async def update_session_field(session_id: str, field: str, value: Any) -> None:
    """Update a specific field in session data."""
    session = await get_session(session_id)
    if session:
        session[field] = value
        await save_session(session_id, session)


async def add_chunk_to_queue(session_id: str, chunk_data: Dict[str, Any]) -> None:
    """Add chunk to Redis queue."""
    redis = await get_redis_client()
    key = f"{CHUNK_QUEUE_PREFIX}{session_id}"
    await redis.rpush(key, json.dumps(chunk_data))
    # Set TTL for queue (7 days)
    await redis.expire(key, 86400 * 7)


async def get_chunks_from_queue(session_id: str) -> List[Dict[str, Any]]:
    """Get all chunks from queue."""
    redis = await get_redis_client()
    key = f"{CHUNK_QUEUE_PREFIX}{session_id}"
    chunks = await redis.lrange(key, 0, -1)
    return [json.loads(chunk) for chunk in chunks]


async def clear_chunk_queue(session_id: str) -> None:
    """Clear chunk queue for session."""
    redis = await get_redis_client()
    key = f"{CHUNK_QUEUE_PREFIX}{session_id}"
    await redis.delete(key)


async def save_processing_state(session_id: str, state: Dict[str, Any]) -> None:
    """Save background processing state to Redis."""
    redis = await get_redis_client()
    key = f"{PROCESSING_STATE_PREFIX}{session_id}"
    await redis.setex(key, 86400 * 7, json.dumps(state))  # 7 days TTL


async def get_processing_state(session_id: str) -> Optional[Dict[str, Any]]:
    """Get background processing state from Redis."""
    redis = await get_redis_client()
    key = f"{PROCESSING_STATE_PREFIX}{session_id}"
    data = await redis.get(key)
    if data:
        return json.loads(data)
    return None


async def save_metadata(session_id: str, metadata: Dict[str, Any]) -> None:
    """Save meeting metadata to Redis."""
    redis = await get_redis_client()
    key = f"{METADATA_PREFIX}{session_id}"
    await redis.setex(key, 86400 * 30, json.dumps(metadata))  # 30 days TTL


async def get_metadata(session_id: str) -> Optional[Dict[str, Any]]:
    """Get meeting metadata from Redis."""
    redis = await get_redis_client()
    key = f"{METADATA_PREFIX}{session_id}"
    data = await redis.get(key)
    if data:
        return json.loads(data)
    return None


# Database configuration storage for analytics agent
async def save_db_config(session_id: str, db_config: Dict[str, Any]) -> None:
    """Save database configuration for a session."""
    try:
        redis = await get_redis_client()
        key = f"{DB_CONFIG_PREFIX}{session_id}"
        # Store with 30 days TTL
        await redis.setex(key, 86400 * 30, json.dumps(db_config))
        logger.info(f"Saved database config for session {session_id}")
    except Exception as e:
        logger.error(f"Failed to save database config: {e}")
        raise


async def get_db_config(session_id: str) -> Optional[Dict[str, Any]]:
    """Get database configuration for a session."""
    try:
        redis = await get_redis_client()
        key = f"{DB_CONFIG_PREFIX}{session_id}"
        data = await redis.get(key)
        if data:
            return json.loads(data)
        return None
    except Exception as e:
        logger.error(f"Failed to get database config: {e}")
        return None


async def delete_db_config(session_id: str) -> None:
    """Delete database configuration for a session."""
    try:
        redis = await get_redis_client()
        key = f"{DB_CONFIG_PREFIX}{session_id}"
        await redis.delete(key)
        logger.info(f"Deleted database config for session {session_id}")
    except Exception as e:
        logger.error(f"Failed to delete database config: {e}")
        raise


async def list_all_sessions(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """List all meeting sessions from Redis, optionally filtered by user_id."""
    try:
        redis = await get_redis_client()
        pattern = f"{SESSION_PREFIX}*"
        keys = []
        cursor = 0
        
        # Scan all keys matching the pattern
        while True:
            cursor, batch = await redis.scan(cursor, match=pattern, count=100)
            keys.extend(batch)
            if cursor == 0:
                break
        
        # Fetch all session data
        sessions = []
        for key in keys:
            try:
                data = await redis.get(key)
                if data:
                    session = json.loads(data)
                    # Extract session_id from key
                    session_id = key.replace(SESSION_PREFIX, "")
                    session["session_id"] = session_id
                    
                    # Filter by user_id if provided
                    if user_id is not None:
                        session_user_id = session.get("user_id")
                        if session_user_id != user_id:
                            continue  # Skip sessions that don't belong to this user
                    
                    sessions.append(session)
            except Exception as e:
                logger.warning(f"Failed to parse session {key}: {e}")
                continue
        
        # Sort by created_at (newest first)
        sessions.sort(
            key=lambda x: x.get("created_at", ""),
            reverse=True
        )
        
        return sessions
    except Exception as e:
        logger.error(f"Failed to list sessions: {e}")
        return []


async def save_interrupt_data(
    session_id: str,
    agent_id: str,
    interrupt_data: Dict[str, Any],
    approval_ids: List[str],
    agent_instance_key: Optional[str] = None,
    auto_approved_decisions: Optional[List[Dict[str, str]]] = None,
    auto_approved_indices: Optional[List[int]] = None,
) -> bool:
    """Save interrupt data for resuming agent execution after approval.
    
    Args:
        session_id: Session ID (used as thread_id)
        agent_id: Agent ID
        interrupt_data: Interrupt data from LangChain (action_requests, review_configs, thread_id)
        approval_ids: List of approval IDs created for each action
        agent_instance_key: Optional key to retrieve agent instance from cache
        auto_approved_decisions: Optional list of auto-approved decisions (for combining with human decisions)
        auto_approved_indices: Optional list of action indices that were auto-approved
    
    Note: The checkpointer preserves conversation state, so we don't need to store the original message.
    """
    try:
        redis = await get_redis_client()
        key = f"hil:interrupt:{session_id}"
        data = {
            "agent_id": agent_id,
            "interrupt_data": interrupt_data,
            "approval_ids": approval_ids,
            "agent_instance_key": agent_instance_key,
            "auto_approved_decisions": auto_approved_decisions or [],
            "auto_approved_indices": auto_approved_indices or [],
            "created_at": datetime.utcnow().isoformat(),
        }
        await redis.setex(key, 3600, json.dumps(data))  # Expire after 1 hour
        logger.info(f"Saved interrupt data for session {session_id} with {len(approval_ids)} approvals, {len(auto_approved_decisions or [])} auto-approved")
        return True
    except Exception as e:
        logger.error(f"Failed to save interrupt data: {e}")
        return False


async def get_interrupt_data(session_id: str) -> Optional[Dict[str, Any]]:
    """Get interrupt data for resuming agent execution."""
    try:
        redis = await get_redis_client()
        key = f"hil:interrupt:{session_id}"
        data = await redis.get(key)
        if data:
            return json.loads(data)
        return None
    except Exception as e:
        logger.error(f"Failed to get interrupt data: {e}")
        return None


async def delete_interrupt_data(session_id: str) -> bool:
    """Delete interrupt data after resuming."""
    try:
        redis = await get_redis_client()
        key = f"hil:interrupt:{session_id}"
        await redis.delete(key)
        logger.info(f"Deleted interrupt data for session {session_id}")
        return True
    except Exception as e:
        logger.error(f"Failed to delete interrupt data: {e}")
        return False

