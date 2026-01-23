"""Redis-based agent cache with config versioning."""

import json
import hashlib
import logging
from typing import Optional, Dict, Any
from datetime import datetime
from ..utils.redis_client import get_redis_client

logger = logging.getLogger(__name__)

# Redis key prefix
AGENT_CONFIG_PREFIX = "agent:config:"
AGENT_CONFIG_HASH_PREFIX = "agent:hash:"


def compute_config_hash(agent_config: Dict[str, Any]) -> str:
    """Compute SHA256 hash of agent config for change detection."""
    # Sort keys for consistent hashing
    config_str = json.dumps(agent_config, sort_keys=True)
    return hashlib.sha256(config_str.encode()).hexdigest()[:16]


async def cache_agent_config(
    agent_id: str,
    user_id: str,
    agent_config: Dict[str, Any],
    ttl_seconds: int = 86400 * 7  # 7 days default
) -> Optional[str]:
    """Cache agent configuration in Redis and return config hash.
    
    Gracefully handles Redis unavailability - returns config_hash even if caching fails.
    """
    config_hash = compute_config_hash(agent_config)
    
    try:
        redis = await get_redis_client()
        cache_key = f"{AGENT_CONFIG_PREFIX}{agent_id}:{user_id}"
        hash_key = f"{AGENT_CONFIG_HASH_PREFIX}{agent_id}:{user_id}"
        
        cache_data = {
            "agent_config": agent_config,
            "config_hash": config_hash,
            "created_at": datetime.utcnow().isoformat(),
        }
        
        # Store config and hash
        await redis.setex(cache_key, ttl_seconds, json.dumps(cache_data))
        await redis.setex(hash_key, ttl_seconds, config_hash)
        
        logger.info(f"Cached agent config for {agent_id} (user: {user_id}, hash: {config_hash})")
    except RuntimeError:
        # Redis not enabled or unavailable - this is OK, we'll just use in-memory cache
        logger.debug(f"Redis not available, skipping cache for agent {agent_id}")
    except Exception as e:
        logger.warning(f"Failed to cache agent config in Redis: {e}")
    
    # Always return config_hash even if Redis caching failed
    return config_hash


async def get_cached_agent_config(
    agent_id: str,
    user_id: str
) -> Optional[Dict[str, Any]]:
    """Get cached agent configuration from Redis.
    
    Returns None if Redis is unavailable or cache miss.
    """
    try:
        redis = await get_redis_client()
        cache_key = f"{AGENT_CONFIG_PREFIX}{agent_id}:{user_id}"
        
        data = await redis.get(cache_key)
        if data:
            cache_data = json.loads(data)
            logger.info(f"Cache HIT for agent config {agent_id} (user: {user_id})")
            return cache_data.get("agent_config")
        
        logger.debug(f"Cache MISS for agent config {agent_id} (user: {user_id})")
        return None
    except RuntimeError:
        # Redis not enabled or unavailable - this is OK, fall back to API
        logger.debug(f"Redis not available, cannot get cached config for agent {agent_id}")
        return None
    except Exception as e:
        logger.warning(f"Failed to get cached agent config: {e}")
        return None


async def get_config_hash(agent_id: str, user_id: str) -> Optional[str]:
    """Get current config hash for agent from Redis.
    
    Returns None if Redis is unavailable.
    """
    try:
        redis = await get_redis_client()
        hash_key = f"{AGENT_CONFIG_HASH_PREFIX}{agent_id}:{user_id}"
        return await redis.get(hash_key)
    except RuntimeError:
        # Redis not enabled or unavailable
        logger.debug(f"Redis not available, cannot get config hash for agent {agent_id}")
        return None
    except Exception as e:
        logger.warning(f"Failed to get config hash: {e}")
        return None


# Redis pub/sub channel for cache invalidation events
CACHE_INVALIDATION_CHANNEL = "agent:cache:invalidate"


async def publish_cache_invalidation(agent_id: str) -> bool:
    """Publish cache invalidation event for an agent_id.
    
    Used by agent_factory service to notify websocket service to clear in-memory cache.
    
    Returns:
        True if published successfully, False otherwise
    """
    try:
        redis = await get_redis_client()
        await redis.publish(CACHE_INVALIDATION_CHANNEL, agent_id)
        logger.info(f"Published cache invalidation event for agent {agent_id}")
        return True
    except RuntimeError:
        logger.debug(f"Redis not available, cannot publish invalidation for agent {agent_id}")
        return False
    except Exception as e:
        logger.warning(f"Failed to publish cache invalidation: {e}")
        return False


async def evict_agent_cache(agent_id: str) -> int:
    """Evict all cache entries for an agent_id (all users).
    
    This function evicts Redis cache entries and publishes an invalidation
    event for in-memory cache clearing.
    
    Returns:
        Number of keys deleted (0 if Redis unavailable)
    """
    try:
        redis = await get_redis_client()
        
        # Find all keys for this agent_id
        pattern_config = f"{AGENT_CONFIG_PREFIX}{agent_id}:*"
        pattern_hash = f"{AGENT_CONFIG_HASH_PREFIX}{agent_id}:*"
        
        deleted = 0
        
        # Delete config keys
        cursor = 0
        while True:
            cursor, keys = await redis.scan(cursor, match=pattern_config, count=100)
            if keys:
                if len(keys) > 0:
                    await redis.delete(*keys)
                    deleted += len(keys)
            if cursor == 0:
                break
        
        # Delete hash keys
        cursor = 0
        while True:
            cursor, keys = await redis.scan(cursor, match=pattern_hash, count=100)
            if keys:
                if len(keys) > 0:
                    await redis.delete(*keys)
                    deleted += len(keys)
            if cursor == 0:
                break
        
        logger.info(f"Evicted {deleted} Redis cache entries for agent {agent_id}")
        
        # Also publish invalidation event for in-memory cache
        await publish_cache_invalidation(agent_id)
        
        return deleted
    except RuntimeError:
        # Redis not enabled or unavailable - this is OK, just log and continue
        logger.debug(f"Redis not available, skipping cache eviction for agent {agent_id}")
        return 0
    except Exception as e:
        logger.warning(f"Failed to evict agent cache from Redis: {e}")
        return 0


