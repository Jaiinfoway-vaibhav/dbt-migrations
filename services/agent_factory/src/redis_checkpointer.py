"""
Redis-based checkpointer for LangGraph state persistence.

Provides fast checkpoint storage using Redis instead of PostgreSQL
for Human-in-the-Loop interrupt/resume operations.
"""

import json
import logging
from typing import Any, Dict, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Try to import LangGraph checkpointer base
try:
    from langgraph.checkpoint.base import BaseCheckpointSaver, Checkpoint, CheckpointMetadata
    from langgraph.checkpoint.base import CheckpointTuple
    LANGGRAPH_AVAILABLE = True
except ImportError:
    logger.warning("LangGraph checkpointing not available - install langgraph")
    LANGGRAPH_AVAILABLE = False
    BaseCheckpointSaver = None
    Checkpoint = None
    CheckpointMetadata = None
    CheckpointTuple = None


class RedisCheckpointSaver(BaseCheckpointSaver if LANGGRAPH_AVAILABLE else object):
    """
    Redis-based checkpointer for LangGraph state persistence.
    
    Stores checkpoints in Redis with TTL for automatic cleanup.
    Uses existing Redis client from websocket service.
    
    Implements BaseCheckpointSaver interface required by LangGraph.
    """
    
    def __init__(self, redis_client=None, ttl_seconds: int = 86400 * 7):  # 7 days default
        """
        Initialize Redis checkpointer.
        
        Args:
            redis_client: Redis client instance (will create if None)
            ttl_seconds: Time-to-live for checkpoints in seconds
        """
        self.redis_client = redis_client
        self.ttl_seconds = ttl_seconds
        self.key_prefix = "langgraph:checkpoint:"
        self._redis_available = False
        self._version_counter = {}  # Track version numbers per thread_id
    
    async def _get_redis(self):
        """Get Redis client, creating if needed."""
        if self.redis_client:
            return self.redis_client
        
        try:
            # Try to use existing Redis client from websocket service
            import sys
            from pathlib import Path
            services_path = Path(__file__).parent.parent.parent
            if str(services_path) not in sys.path:
                sys.path.insert(0, str(services_path))
            
            from websocket.src.utils.redis_client import get_redis_client
            self.redis_client = await get_redis_client()
            self._redis_available = True
            return self.redis_client
        except Exception as e:
            logger.warning(f"Could not get Redis client: {e}")
            self._redis_available = False
            return None
    
    def _make_key(self, thread_id: str, checkpoint_ns: str = "") -> str:
        """Generate Redis key for checkpoint."""
        ns_part = f"{checkpoint_ns}:" if checkpoint_ns else ""
        return f"{self.key_prefix}{ns_part}{thread_id}"
    
    async def put(
        self,
        thread_id: str,
        checkpoint: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
        checkpoint_ns: str = "",
    ) -> str:
        """
        Save a checkpoint to Redis.
        
        Args:
            thread_id: Thread/session ID
            checkpoint: Checkpoint state data
            metadata: Optional metadata
            checkpoint_ns: Namespace for checkpoint
        
        Returns:
            Checkpoint ID (timestamp-based)
        """
        redis = await self._get_redis()
        if not redis:
            logger.warning("Redis not available, checkpoint not saved")
            return ""
        
        try:
            checkpoint_id = datetime.utcnow().isoformat()
            
            checkpoint_data = {
                "checkpoint_id": checkpoint_id,
                "thread_id": thread_id,
                "checkpoint": checkpoint,
                "metadata": metadata or {},
                "created_at": datetime.utcnow().isoformat(),
            }
            
            key = self._make_key(thread_id, checkpoint_ns)
            await redis.setex(
                key,
                self.ttl_seconds,
                json.dumps(checkpoint_data)
            )
            
            logger.debug(f"Saved checkpoint {checkpoint_id} for thread {thread_id}")
            return checkpoint_id
        
        except Exception as e:
            logger.error(f"Error saving checkpoint: {e}", exc_info=True)
            return ""
    
    async def get(
        self,
        thread_id: str,
        checkpoint_ns: str = "",
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve a checkpoint from Redis.
        
        Args:
            thread_id: Thread/session ID
            checkpoint_ns: Namespace for checkpoint
        
        Returns:
            Checkpoint data or None if not found
        """
        redis = await self._get_redis()
        if not redis:
            return None
        
        try:
            key = self._make_key(thread_id, checkpoint_ns)
            data = await redis.get(key)
            
            if not data:
                return None
            
            checkpoint_data = json.loads(data)
            logger.debug(f"Retrieved checkpoint for thread {thread_id}")
            return checkpoint_data
        
        except Exception as e:
            logger.error(f"Error retrieving checkpoint: {e}", exc_info=True)
            return None
    
    async def list(
        self,
        thread_id: Optional[str] = None,
        checkpoint_ns: str = "",
        limit: int = 100,
    ) -> list[Dict[str, Any]]:
        """
        List checkpoints.
        
        Args:
            thread_id: Optional thread ID filter
            checkpoint_ns: Namespace filter
            limit: Maximum results
        
        Returns:
            List of checkpoint data
        """
        redis = await self._get_redis()
        if not redis:
            return []
        
        try:
            pattern = self._make_key(thread_id or "*", checkpoint_ns)
            checkpoints = []
            
            cursor = 0
            while len(checkpoints) < limit:
                cursor, keys = await redis.scan(cursor, match=pattern, count=100)
                for key in keys:
                    data = await redis.get(key)
                    if data:
                        checkpoints.append(json.loads(data))
                if cursor == 0:
                    break
            
            return checkpoints[:limit]
        
        except Exception as e:
            logger.error(f"Error listing checkpoints: {e}", exc_info=True)
            return []
    
    async def delete(
        self,
        thread_id: str,
        checkpoint_ns: str = "",
    ) -> bool:
        """
        Delete a checkpoint.
        
        Args:
            thread_id: Thread/session ID
            checkpoint_ns: Namespace for checkpoint
        
        Returns:
            True if deleted, False otherwise
        """
        redis = await self._get_redis()
        if not redis:
            return False
        
        try:
            key = self._make_key(thread_id, checkpoint_ns)
            result = await redis.delete(key)
            logger.debug(f"Deleted checkpoint for thread {thread_id}")
            return result > 0
        
        except Exception as e:
            logger.error(f"Error deleting checkpoint: {e}", exc_info=True)
            return False
    
    def get_next_version(self, thread_id: str, checkpoint_ns: str = "") -> int:
        """
        Get the next version number for a thread.
        
        This is required by LangGraph's BaseCheckpointSaver interface.
        LangGraph uses version numbers to track checkpoint history.
        
        Args:
            thread_id: Thread/session ID
            checkpoint_ns: Namespace for checkpoint
        
        Returns:
            Next version number (incremented from last)
        """
        key = f"{thread_id}:{checkpoint_ns}" if checkpoint_ns else thread_id
        if key not in self._version_counter:
            self._version_counter[key] = 0
        self._version_counter[key] += 1
        logger.debug(f"Next version for {key}: {self._version_counter[key]}")
        return self._version_counter[key]
    
    async def put_writes(
        self,
        thread_id: str,
        writes: list,
        task_id: Optional[str] = None,
        checkpoint_ns: str = "",
    ) -> Optional[CheckpointTuple]:
        """
        Save checkpoint writes (required by BaseCheckpointSaver).
        
        Args:
            thread_id: Thread/session ID
            writes: List of write operations
            task_id: Optional task ID
            checkpoint_ns: Namespace for checkpoint
        
        Returns:
            CheckpointTuple or None
        """
        if not LANGGRAPH_AVAILABLE:
            logger.warning("LangGraph not available, cannot use put_writes")
            return None
        
        try:
            version = self.get_next_version(thread_id, checkpoint_ns)
            
            # Build checkpoint from writes
            checkpoint_data = {}
            for write in writes:
                if isinstance(write, dict):
                    checkpoint_data.update(write)
            
            # Create checkpoint metadata
            metadata = CheckpointMetadata(
                source="write",
                step=-1,  # Will be set by LangGraph
                writes=writes,
            )
            
            # Save to Redis
            checkpoint_id = await self.put(
                thread_id=thread_id,
                checkpoint=checkpoint_data,
                metadata=metadata.dict() if hasattr(metadata, 'dict') else {},
                checkpoint_ns=checkpoint_ns,
            )
            
            if checkpoint_id:
                checkpoint = Checkpoint(
                    v=version,
                    id=checkpoint_id,
                    ts=datetime.utcnow().isoformat(),
                )
                return CheckpointTuple(
                    config={"configurable": {"thread_id": thread_id}},
                    checkpoint=checkpoint,
                    metadata=metadata,
                    parent_checkpoint_id=None,
                )
            
            return None
        except Exception as e:
            logger.error(f"Error in put_writes: {e}", exc_info=True)
            return None
    
    async def list(
        self,
        config: Dict[str, Any],
        filter: Optional[Dict[str, Any]] = None,
        before: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> list[CheckpointTuple]:
        """
        List checkpoints (required by BaseCheckpointSaver).
        
        Args:
            config: Configuration dict with thread_id
            filter: Optional filter criteria
            before: Optional checkpoint ID to list before
            limit: Maximum results
        
        Returns:
            List of CheckpointTuple
        """
        if not LANGGRAPH_AVAILABLE:
            return []
        
        try:
            thread_id = config.get("configurable", {}).get("thread_id", "")
            if not thread_id:
                return []
            
            checkpoint_ns = config.get("configurable", {}).get("checkpoint_ns", "")
            
            # Get checkpoint data from Redis
            checkpoint_data = await self.get(thread_id, checkpoint_ns)
            if not checkpoint_data:
                return []
            
            # Convert to CheckpointTuple
            checkpoint = Checkpoint(
                v=checkpoint_data.get("checkpoint_id", "0"),
                id=checkpoint_data.get("checkpoint_id", ""),
                ts=checkpoint_data.get("created_at", ""),
            )
            
            metadata = CheckpointMetadata(**checkpoint_data.get("metadata", {}))
            
            return [CheckpointTuple(
                config=config,
                checkpoint=checkpoint,
                metadata=metadata,
                parent_checkpoint_id=None,
            )]
        except Exception as e:
            logger.error(f"Error in list: {e}", exc_info=True)
            return []

